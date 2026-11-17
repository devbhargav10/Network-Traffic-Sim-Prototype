
import csv, ipaddress, queue, random, socket, subprocess, threading, time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from tkinter import ttk, messagebox, filedialog
from urllib.parse import urlsplit
from http.client import HTTPConnection, HTTPSConnection

DEFAULT_TARGETS = """Server,10.6.1.41,22;80;443;445;3389;8080,53;123,http://10.6.1.41/
Device-1,10.6.1.55,22;23;80;443;830,161,
Device-2,10.5.1.17,22;23;80;443;830,161,
Device-3,10.5.1.12,22;23;80;443;830,161,"""
DEFAULT_BOTS = "\n".join(f"10.5.1.{i}" for i in range(61, 71))

class RateLimiter:
    def __init__(self, rate):
        self.interval = 1.0 / rate
        self.lock = threading.Lock()
        self.next_at = time.monotonic()
    def wait(self, stop):
        with self.lock:
            now = time.monotonic()
            delay = max(0, self.next_at - now)
            self.next_at = max(now, self.next_at) + self.interval
        return not stop.wait(delay)

class Simulator(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NDR Lab Traffic Simulator")
        self.geometry("1080x790")
        self.minsize(900, 650)
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.running = False
        self.executor = None
        self.futures = []
        self.csv_file = None
        self.csv_writer = None
        self.csv_path = Path("ndr_gui_traffic_log.csv")
        self.count = 0
        self.count_lock = threading.Lock()
        self.event_times = []
        self.protocol_counts = {}
        self.build()
        self.after(150, self.drain)
        self.protocol("WM_DELETE_WINDOW", self.close)

    def build(self):
        root = ttk.Frame(self, padding=10); root.pack(fill="both", expand=True)
        ttk.Label(root, text="NDR Lab Traffic Simulator", font=("Segoe UI",17,"bold")).pack(anchor="w")
        ttk.Label(root, text="LAN/NDR lab traffic • bounded anomaly scenarios • synthetic flow telemetry • CSV logging").pack(anchor="w", pady=(0,8))
        upper = ttk.Frame(root); upper.pack(fill="both", expand=True)
        left = ttk.Frame(upper); left.pack(side="left", fill="both", expand=True, padx=(0,10))
        right = ttk.Frame(upper); right.pack(side="left", fill="y")

        worker_row = ttk.LabelFrame(left, text="Concurrent traffic workers", padding=7)
        worker_row.pack(fill="x", pady=(0,8))
        self.workers = tk.StringVar(value="10")
        ttk.Label(worker_row, text="Workers (1-10):").pack(side="left")
        ttk.Entry(worker_row, textvariable=self.workers, width=6).pack(side="left", padx=6)
        ttk.Label(worker_row, text="Uses the PC's genuine interface address").pack(side="left")

        tg = ttk.LabelFrame(left, text="Targets — one per line", padding=7); tg.pack(fill="both", expand=True)
        ttk.Label(tg, text="Format: Name,IP,TCP ports,UDP ports,HTTP/HTTPS URL (use ; between ports)").pack(anchor="w")
        self.target_text = tk.Text(tg, height=8, font=("Consolas",9), wrap="none")
        self.target_text.pack(fill="both", expand=True, pady=(4,0))
        self.target_text.insert("1.0", DEFAULT_TARGETS)

        types = ttk.LabelFrame(left, text="Traffic types", padding=8); types.pack(fill="x", pady=8)
        self.vars = {}
        items = [("HTTP GET","http"),("HTTPS GET","https"),("TCP connect","tcp"),
                 ("UDP datagram","udp"),("ICMP ping","icmp"),("High-volume profile","high"),
                 ("Bounded ICMP burst","burst"),
                 ("TCP SYN/connection-rate test (completed connects)","synrate"),
                 ("UDP packet-rate test (bounded datagrams)","udprate"),
                 ("FTP service check (port 21; no login)","ftp"),
                 ("SFTP/SSH service check (port 22; no login)","sftp"),
                 ("Synthetic NetFlow/IPFIX telemetry","netflow"),
                 ("Synthetic sFlow-style telemetry","sflow"),
                 ("Recon simulation (allowlisted ports)","recon"),
                 ("C&C-style periodic beacon (benign GET)","beacon"),
                 ("Data-hoarding pattern (bounded repeated GET)","hoard"),
                 ("DDoS indicator simulation (bounded ICMP burst)","ddos"),
                 ("Randomized allowlisted target rotation","random")]
        for i,(label,key) in enumerate(items):
            v=tk.BooleanVar(value=key in ("http","https","tcp","udp","icmp"))
            self.vars[key]=v
            ttk.Checkbutton(types,text=label,variable=v).grid(row=i//4,column=i%4,sticky="w",padx=5,pady=3)

        cfg=ttk.LabelFrame(left,text="Run limits",padding=8); cfg.pack(fill="x")
        self.duration=tk.StringVar(value="300"); self.rate=tk.StringVar(value="5")
        self.max_events=tk.StringVar(value="5000"); self.timeout=tk.StringVar(value="2")
        self.burst_pps=tk.StringVar(value="3"); self.burst_secs=tk.StringVar(value="5")
        self.latency_ms=tk.StringVar(value="0"); self.delay_ms=tk.StringVar(value="0"); self.drop_pct=tk.StringVar(value="0")
        fields=[("Duration seconds",self.duration),("Global events/second",self.rate),
                ("Maximum total events",self.max_events),("Request timeout seconds",self.timeout),
                ("ICMP burst pps (max 5)",self.burst_pps),("ICMP burst seconds (max 10)",self.burst_secs),
                ("Latency ms (max 2000)",self.latency_ms),
                ("Additional delay ms (max 2000)",self.delay_ms),
                ("Simulated packet drop % (max 30)",self.drop_pct)]
        for i,(label,var) in enumerate(fields):
            cell=ttk.Frame(cfg); cell.grid(row=i//2,column=i%2,sticky="ew",padx=5,pady=3)
            ttk.Label(cell,text=label).pack(anchor="w"); ttk.Entry(cell,textvariable=var,width=12).pack(anchor="w")
        cfg.columnconfigure(0,weight=1); cfg.columnconfigure(1,weight=1)

        tele=ttk.LabelFrame(left,text="Synthetic flow telemetry collector (optional)",padding=8)
        tele.pack(fill="x",pady=(6,0))
        self.collector_ip=tk.StringVar(value="10.6.1.41")
        self.collector_port=tk.StringVar(value="2055")
        ttk.Label(tele,text="Private collector IP").grid(row=0,column=0,sticky="w")
        ttk.Entry(tele,textvariable=self.collector_ip,width=16).grid(row=0,column=1,sticky="w",padx=5)
        ttk.Label(tele,text="UDP port").grid(row=0,column=2,sticky="w")
        ttk.Entry(tele,textvariable=self.collector_port,width=8).grid(row=0,column=3,sticky="w",padx=5)
        ttk.Label(tele,text="Sends clearly labelled synthetic JSON flow samples; not standards-compliant NetFlow/IPFIX/sFlow.").grid(row=1,column=0,columnspan=4,sticky="w",pady=(4,0))

        act=ttk.LabelFrame(right,text="Controls",padding=9); act.pack(fill="x")
        self.start_btn=ttk.Button(act,text="Start simulation",command=self.start); self.start_btn.pack(fill="x",pady=3)
        self.stop_btn=ttk.Button(act,text="Stop",command=self.stop,state="disabled"); self.stop_btn.pack(fill="x",pady=3)
        ttk.Button(act,text="Load target list",command=self.load_targets).pack(fill="x",pady=3)
        ttk.Button(act,text="Save target list",command=self.save_targets).pack(fill="x",pady=3)
        ttk.Button(act,text="Choose CSV log",command=self.choose_log).pack(fill="x",pady=3)

        status=ttk.LabelFrame(right,text="Status",padding=9); status.pack(fill="x",pady=8)
        self.status=tk.StringVar(value="Idle")
        self.count_text=tk.StringVar(value="Events: 0")
        # Initialize every dashboard StringVar before Start can reference it.
        self.rate_text=tk.StringVar(value="Observed events/sec: 0")
        self.protocol_text=tk.StringVar(value="Traffic: —")
        ttk.Label(status,textvariable=self.status,wraplength=190).pack(anchor="w")
        ttk.Label(status,textvariable=self.count_text).pack(anchor="w",pady=(5,0))
        ttk.Label(status,textvariable=self.rate_text).pack(anchor="w",pady=(3,0))
        ttk.Label(status,textvariable=self.protocol_text,wraplength=210).pack(anchor="w",pady=(3,0))
        safe=ttk.LabelFrame(right,text="Safety limits",padding=9); safe.pack(fill="x")
        ttk.Label(safe,text="Private IPv4 targets only.\nNo source-IP spoofing.\nUp to 10 concurrent workers.\nGlobal cap: 20 events/sec total.\nICMP burst: max 5 pps for 10 sec.\nImpairment affects generated traffic only; it does not shape the network interface.",wraplength=190,justify="left").pack(anchor="w")

        log=ttk.LabelFrame(root,text="Live event log",padding=6); log.pack(fill="both",expand=True,pady=(8,0))
        self.log=tk.Text(log,height=12,font=("Consolas",8),state="disabled",wrap="none")
        self.log.pack(side="left",fill="both",expand=True)
        sb=ttk.Scrollbar(log,orient="vertical",command=self.log.yview); sb.pack(side="right",fill="y")
        self.log.configure(yscrollcommand=sb.set)

    def parse_targets(self):
        targets=[]
        for n,line in enumerate(self.target_text.get("1.0","end").splitlines(),1):
            if not line.strip() or line.strip().startswith("#"): continue
            p=[x.strip() for x in line.split(",")]
            if len(p)!=5: raise ValueError(f"Line {n}: use Name,IP,TCP ports,UDP ports,URL")
            name,ip,tcp_s,udp_s,url=p
            addr=ipaddress.ip_address(ip)
            if addr.version!=4 or not addr.is_private or addr.is_loopback or addr.is_link_local:
                raise ValueError(f"Line {n}: only private, non-loopback IPv4 targets are allowed")
            def ports(s):
                vals=[]
                for x in s.split(";") if s else []:
                    q=int(x)
                    if not 1<=q<=65535: raise ValueError(f"Line {n}: invalid port {q}")
                    vals.append(q)
                return vals
            if url and not url.startswith(("http://","https://")): raise ValueError(f"Line {n}: URL must be HTTP or HTTPS")
            targets.append({"name":name or ip,"ip":ip,"tcp":ports(tcp_s),"udp":ports(udp_s),"url":url})
        if not targets: raise ValueError("Enter at least one target")
        return targets

    def settings(self):
        targets=self.parse_targets()
        workers=int(self.workers.get())
        duration=int(self.duration.get()); rate=float(self.rate.get())
        max_events=int(self.max_events.get()); timeout=float(self.timeout.get())
        pps=int(self.burst_pps.get()); secs=int(self.burst_secs.get())
        latency=float(self.latency_ms.get()); delay=float(self.delay_ms.get()); drop=float(self.drop_pct.get())
        if not 1<=duration<=3600: raise ValueError("Duration must be 1-3600 seconds")
        if not 0.1<=rate<=20: raise ValueError("Global rate must be 0.1-20 events/sec")
        if not 1<=max_events<=50000: raise ValueError("Maximum events must be 1-50000")
        if not 0.5<=timeout<=10: raise ValueError("Timeout must be 0.5-10 seconds")
        if not 1<=pps<=5 or not 1<=secs<=10: raise ValueError("ICMP burst max: 5 pps and 10 seconds")
        if not 1<=workers<=10: raise ValueError("Workers must be 1-10")
        if not 0<=latency<=2000: raise ValueError("Added delay must be 0-2000 ms")
        if not 0<=delay<=2000: raise ValueError("Additional delay must be 0-2000 ms")
        if not 0<=drop<=30: raise ValueError("Simulated packet drop must be 0-30%")
        collector_ip=str(ipaddress.ip_address(self.collector_ip.get().strip()))
        if not ipaddress.ip_address(collector_ip).is_private:
            raise ValueError("Telemetry collector must use a private IPv4 address")
        collector_port=int(self.collector_port.get())
        if not 1<=collector_port<=65535: raise ValueError("Invalid telemetry UDP port")
        selected=[k for k,v in self.vars.items() if v.get()]
        if not selected: raise ValueError("Select at least one traffic type")
        return targets,workers,duration,rate,max_events,timeout,pps,secs,selected,latency,delay,drop,collector_ip,collector_port

    def start(self):
        if self.running: return
        try: cfg=self.settings()
        except Exception as e: messagebox.showerror("Settings error",str(e)); return
        targets,workers,duration,rate,max_events,timeout,pps,secs,selected,latency,delay,drop,collector_ip,collector_port=cfg
        if "burst" in selected:
            if not messagebox.askyesno("Bounded ICMP burst", f"At most {pps*secs} ICMP echo requests per target. This is not a DDoS test. Continue?"): return
        if (latency or delay or drop) and not messagebox.askyesno("Traffic impairment", "These settings delay or intentionally skip only traffic generated by this simulator. They do not degrade other applications or shape the network interface. Continue?"):
            return
        self.stop_event.clear(); self.running=True; self.count=0
        self.event_times=[]; self.protocol_counts={}
        self.count_text.set("Events: 0"); self.rate_text.set("Observed events/sec: 0"); self.protocol_text.set("Traffic: —")
        self.limiter=RateLimiter(rate); self.max_events_run=max_events; self.targets_current=targets
        self.impairment={"latency_ms":latency,"delay_ms":delay,"drop_pct":drop}
        self.collector=(collector_ip,collector_port)
        self.csv_file=self.csv_path.open("a",newline="",encoding="utf-8"); self.csv_writer=csv.writer(self.csv_file)
        if self.csv_file.tell()==0: self.csv_writer.writerow(["timestamp_utc","target","target_ip","traffic","destination","result","detail"])
        self.start_btn.configure(state="disabled"); self.stop_btn.configure(state="normal")
        self.status.set("Running concurrent workers")
        self.add_log(f"START: {len(targets)} targets; {workers} workers; global cap {rate}/sec; latency={latency}ms; delay={delay}ms; simulated drop={drop}%")
        self.executor=ThreadPoolExecutor(max_workers=workers)
        self.futures=[self.executor.submit(self.worker,duration,timeout,pps,secs,selected) for _ in range(workers)]

    def reserve(self):
        with self.count_lock:
            if self.count>=self.max_events_run: return False
            self.count+=1
            return True

    def emit(self,t,traffic,dest,result,detail):
        row=[datetime.now(timezone.utc).isoformat(timespec="seconds"),t["name"],t["ip"],traffic,dest,result,detail]
        self.events.put(row)

    def apply_impairment(self):
        """Delay or skip only this simulator's generated event; no OS/network shaping."""
        delay=self.impairment["latency_ms"] + self.impairment["delay_ms"]
        if delay and self.stop_event.wait(delay/1000.0): return "stopped"
        if self.impairment["drop_pct"] and random.random() < self.impairment["drop_pct"]/100.0:
            return "simulated-drop"
        return None

    def worker(self,duration,timeout,pps,secs,selected):
        end=time.monotonic()+duration
        normal=[x for x in selected if x!="burst"]
        while not self.stop_event.is_set() and time.monotonic()<end:
            with self.count_lock:
                if self.count>=self.max_events_run: break
            kind=random.choice(normal) if normal else "burst"
            active_target = random.choice(self.targets_current)
            if kind == "random":
                # Rotate only across the explicitly configured allowlist.
                kind = random.choice(["tcp", "udp", "icmp"])
            if kind=="burst":
                for _ in range(pps*secs):
                    if self.stop_event.is_set() or not self.reserve(): break
                    if not self.limiter.wait(self.stop_event): break
                    impairment=self.apply_impairment()
                    if impairment:
                        if impairment=="stopped": break
                        self.emit(active_target,"ICMP bounded burst",active_target["ip"],"simulated-drop","Skipped by configured simulator packet-drop percentage")
                        continue
                    result,detail=self.ping(active_target["ip"],timeout)
                    self.emit(active_target,"ICMP bounded burst",active_target["ip"],result,detail)
                    time.sleep(1/pps)
                selected=[x for x in selected if x!="burst"]
                if not selected: break
                normal=[x for x in selected if x!="burst"]
                continue
            if not self.reserve() or not self.limiter.wait(self.stop_event): break
            impairment=self.apply_impairment()
            if impairment:
                if impairment=="stopped": break
                self.emit(active_target,kind.upper(),active_target["ip"],"simulated-drop","Skipped by configured simulator packet-drop percentage")
                continue
            if kind=="icmp" or kind=="ddos":
                result,detail=self.ping(active_target["ip"],timeout); traffic="ICMP bounded anomaly"; dest=active_target["ip"]
            elif kind in ("ftp","sftp"):
                port=21 if kind=="ftp" else 22
                result,detail=self.tcp(active_target["ip"],port,timeout)
                traffic="FTP service check" if kind=="ftp" else "SFTP/SSH service check"
                dest=f"{active_target['ip']}:{port}"
                detail += "; no credentials or file transfer attempted"
            elif kind in ("netflow","sflow"):
                result,detail=self.send_synthetic_flow(kind,active_target)
                traffic="Synthetic NetFlow/IPFIX sample" if kind=="netflow" else "Synthetic sFlow-style sample"
                dest=f"{self.collector[0]}:{self.collector[1]}"
            elif kind=="recon":
                port=random.choice(active_target["tcp"]) if active_target["tcp"] else 443
                result,detail=self.tcp(active_target["ip"],port,timeout)
                traffic="Recon simulation (single allowlisted port)"
                dest=f"{active_target['ip']}:{port}"
            elif kind=="beacon":
                url=active_target["url"]
                if url.startswith(("http://","https://")):
                    result,detail=self.http(url,timeout); traffic="Periodic beacon simulation"; dest=url
                else:
                    result,detail="skipped","Configure an HTTP/HTTPS URL"; traffic="Periodic beacon simulation"; dest=active_target["ip"]
                time.sleep(2)
            elif kind=="hoard":
                url=active_target["url"]
                if url.startswith(("http://","https://")):
                    result,detail=self.http(url,timeout); traffic="Bounded repeated GET / data-access pattern"; dest=url
                else:
                    result,detail="skipped","Configure an HTTP/HTTPS URL"; traffic="Bounded repeated GET / data-access pattern"; dest=active_target["ip"]
            elif kind in ("http","https"):
                url=active_target["url"]
                if not url or (kind=="http" and not url.startswith("http://")) or (kind=="https" and not url.startswith("https://")):
                    result,detail="skipped","Configure matching HTTP/HTTPS URL"; traffic=kind.upper(); dest=url or active_target["ip"]
                else:
                    result,detail=self.http(url,timeout); traffic=kind.upper(); dest=url
            elif kind in ("tcp","synrate","high"):
                # synrate is a normal TCP connect() test: OS completes/tears down
                # the handshake. It is NOT a raw SYN flood.
                proto="tcp" if kind in ("tcp","synrate") else random.choice(["tcp","udp","icmp"])
                if proto=="tcp" and active_target["tcp"]:
                    port=random.choice(active_target["tcp"]); result,detail=self.tcp(active_target["ip"],port,timeout)
                    traffic=("TCP-CONNECTION-RATE" if kind=="synrate" else ("HIGH-TCP" if kind=="high" else "TCP"))
                    dest=f"{active_target['ip']}:{port}"
                elif proto=="udp" and active_target["udp"]:
                    port=random.choice(active_target["udp"]); result,detail=self.udp(active_target["ip"],port)
                    traffic="HIGH-UDP"; dest=f"{active_target['ip']}:{port}"
                else:
                    result,detail=self.ping(active_target["ip"],timeout); traffic="HIGH-ICMP" if kind=="high" else "ICMP"; dest=active_target["ip"]
            elif kind in ("udp","udprate"):
                if not active_target["udp"]: result,detail="skipped","No UDP ports configured"; dest=active_target["ip"]
                else:
                    port=random.choice(active_target["udp"]); result,detail=self.udp(active_target["ip"],port); dest=f"{active_target['ip']}:{port}"
                traffic="UDP-PACKET-RATE" if kind=="udprate" else "UDP"
            else: continue
            self.emit(active_target,traffic,dest,result,detail)

    def ping(self,ip,timeout):
        try:
            r=subprocess.run(["ping","-n","1","-w",str(int(timeout*1000)),ip],capture_output=True,text=True,timeout=timeout+2,
                             creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            return ("reply" if r.returncode==0 else "no-reply","one ICMP echo request")
        except Exception as e: return "error",str(e)[:120]

    def send_synthetic_flow(self,kind,target):
        # Synthetic JSON telemetry for collector pipeline testing only.
        # This is NOT a standards-compliant NetFlow/IPFIX or sFlow encoder.
        sample={
            "format":"synthetic-flow-lab",
            "type":"netflow-ipfix-like" if kind=="netflow" else "sflow-like",
            "timestamp":datetime.now(timezone.utc).isoformat(),
            "src_ip":target["ip"],
            "dst_ip":self.collector[0],
            "protocol":random.choice(["TCP","UDP","ICMP"]),
            "src_port":random.randint(20000,60000),
            "dst_port":random.choice([80,443,53,22]),
            "packets":random.randint(1,40),
            "bytes":random.randint(64,64000),
            "scenario":random.choice(["baseline","recon","periodic-beacon","bulk-transfer"])
        }
        try:
            payload=__import__("json").dumps(sample).encode()
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
                sock.sendto(payload,self.collector)
            return "synthetic-sample-sent",f"{len(payload)} byte JSON sample; not native flow protocol"
        except OSError as e:
            return "error",str(e)[:120]

    def tcp(self,ip,port,timeout):
        try:
            with socket.create_connection((ip,port),timeout=timeout): return "connected","TCP handshake completed"
        except OSError as e: return "not-connected",str(e)[:120]

    def udp(self,ip,port):
        payload=b"NDR-GUI-LAB-"+str(random.randint(100000,999999)).encode()
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
                s.sendto(payload,(ip,port))
            return "sent",f"{len(payload)} byte datagram; delivery not confirmed"
        except OSError as e: return "error",str(e)[:120]

    def http(self,url,timeout):
        conn=None
        try:
            u=urlsplit(url)
            port=u.port or (443 if u.scheme=="https" else 80)
            cls=HTTPSConnection if u.scheme=="https" else HTTPConnection
            conn=cls(u.hostname,port=port,timeout=timeout)
            path=(u.path or "/") + (("?" + u.query) if u.query else "")
            conn.request("GET",path,headers={"User-Agent":"NDR-GUI-Lab/1.0"})
            response=conn.getresponse(); response.read(256)
            return f"http-{response.status}","HTTP GET completed"
        except Exception as e: return "failed",str(e)[:120]
        finally:
            if conn:
                try: conn.close()
                except Exception: pass

    def stop(self):
        self.stop_event.set(); self.status.set("Stopping..."); self.stop_btn.configure(state="disabled")

    def drain(self):
        try:
            while True:
                row=self.events.get_nowait()
                if self.csv_writer:
                    self.csv_writer.writerow(row); self.csv_file.flush()
                self.add_log(" | ".join(map(str,row)))
                now=time.monotonic()
                self.event_times.append(now)
                self.event_times=[t for t in self.event_times if now-t <= 1.0]
                proto=str(row[3])
                self.protocol_counts[proto]=self.protocol_counts.get(proto,0)+1
                self.count_text.set(f"Events: {self.count} / {self.max_events_run}")
                self.rate_text.set(f"Observed events/sec: {len(self.event_times)}")
                top=sorted(self.protocol_counts.items(),key=lambda x:x[1],reverse=True)[:4]
                self.protocol_text.set("Traffic: " + ", ".join(f"{k}={v}" for k,v in top))
        except queue.Empty: pass
        if self.running and self.futures and all(f.done() for f in self.futures):
            self.running=False; self.start_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
            self.status.set("Completed / stopped"); self.add_log("RUN FINISHED")
            if self.csv_file: self.csv_file.close(); self.csv_file=None
            self.executor.shutdown(wait=False)
        self.after(150,self.drain)

    def add_log(self,text):
        self.log.configure(state="normal"); self.log.insert("end",text+"\n")
        self.log.see("end"); self.log.configure(state="disabled")

    def load_targets(self):
        p=filedialog.askopenfilename(filetypes=[("Text files","*.txt"),("All files","*.*")])
        if p:
            self.target_text.delete("1.0","end"); self.target_text.insert("1.0",Path(p).read_text(encoding="utf-8"))

    def save_targets(self):
        p=filedialog.asksaveasfilename(defaultextension=".txt",filetypes=[("Text files","*.txt")])
        if p: Path(p).write_text(self.target_text.get("1.0","end"),encoding="utf-8")

    def choose_log(self):
        p=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV files","*.csv")])
        if p: self.csv_path=Path(p)

    def close(self):
        self.stop_event.set()
        try:
            if self.executor: self.executor.shutdown(wait=False,cancel_futures=True)
            if self.csv_file: self.csv_file.close()
        except Exception: pass
        self.destroy()

if __name__=="__main__":
    Simulator().mainloop()
