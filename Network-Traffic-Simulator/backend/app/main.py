import asyncio, random, re
from datetime import datetime, timezone
from ipaddress import ip_address, IPv4Address
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select
from .database import Base, engine, get_db, SessionLocal
from .models import Host, Device, Scenario, Experiment
from .schemas import HostIn, HostOut, DeviceIn, DeviceOut, ExperimentIn, ExperimentOut

app = FastAPI(title="Network Traffic Simulator API", version="1.0.0", description="Phase 1: internal simulation only; no network packets are transmitted.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3010","http://127.0.0.1:3010"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

SCENARIOS = [
    ("icmp-activity","ICMP Activity","Logical ICMP request/reply activity profile.","ICMP"),
    ("tcp-activity","TCP Connection Activity","Logical short-lived TCP connection profile.","TCP"),
    ("udp-activity","UDP Traffic","Logical bounded UDP datagram profile.","UDP"),
    ("dns-activity","DNS Activity","Logical DNS query activity for a configured lab resolver.","DNS"),
    ("http-activity","HTTP Activity","Logical HTTP request activity for a lab web server.","HTTP"),
    ("recon-emulation","Port Scan Emulation","Synthetic reconnaissance event; no real scanning.","SYNTHETIC"),
    ("mixed-traffic","Mixed Traffic","Combination of benign logical traffic profiles.","MIXED"),
]

def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(Scenario).limit(1)) is None:
            for sid,name,desc,proto in SCENARIOS:
                db.add(Scenario(id=sid,name=name,description=desc,protocol=proto))
        if db.scalar(select(Host).limit(1)) is None:
            for i in range(1,51):
                mac = f"02:4e:54:{(i>>16)&255:02x}:{(i>>8)&255:02x}:{i&255:02x}"
                db.add(Host(hostname=f"NTS-HOST-{i:03d}",ip_address=f"192.168.250.{i}",mac_address=mac,
                            operating_system=["Windows 11","Windows 10","Ubuntu 24.04"][((i-1)%3)],
                            category=["Workstation","Server","Lab client"][((i-1)%3)]))
        db.commit()
    finally:
        db.close()

@app.on_event("startup")
def startup(): seed()

def safe_private_ip(value):
    try:
        addr = ip_address(str(value))
    except ValueError:
        raise HTTPException(422, "Enter a valid IP address.")
    if not isinstance(addr, IPv4Address) or not addr.is_private or addr.is_multicast or addr.is_unspecified or addr.is_loopback:
        raise HTTPException(422, "Only private, non-loopback IPv4 lab addresses are accepted.")
    if str(addr).endswith(".255"):
        raise HTTPException(422, "Broadcast-style addresses are not accepted.")
    return str(addr)

@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    return {"status":"ok","phase":"1","network_transmission_enabled":False,"database":"connected"}

@app.get("/api/hosts", response_model=list[HostOut])
def hosts(q: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Host).order_by(Host.hostname)
    rows = db.scalars(stmt).all()
    if q:
        q=q.lower()
        rows=[x for x in rows if q in x.hostname.lower() or q in x.ip_address or q in x.operating_system.lower()]
    return rows

@app.post("/api/hosts", response_model=HostOut, status_code=201)
def create_host(data: HostIn, db: Session = Depends(get_db)):
    ip=safe_private_ip(data.ip_address)
    row=Host(**data.model_dump(exclude={"ip_address"}),ip_address=ip)
    db.add(row)
    try: db.commit(); db.refresh(row)
    except IntegrityError: db.rollback(); raise HTTPException(409,"Hostname, IP address, or MAC address already exists.")
    return row

@app.put("/api/hosts/{host_id}", response_model=HostOut)
def update_host(host_id: str, data: HostIn, db: Session = Depends(get_db)):
    row=db.get(Host,host_id)
    if not row: raise HTTPException(404,"Host not found.")
    for k,v in data.model_dump().items(): setattr(row,k,safe_private_ip(v) if k=="ip_address" else v)
    try: db.commit(); db.refresh(row)
    except IntegrityError: db.rollback(); raise HTTPException(409,"Hostname, IP address, or MAC address already exists.")
    return row

@app.delete("/api/hosts/{host_id}")
def delete_host(host_id: str, db: Session = Depends(get_db)):
    row=db.get(Host,host_id)
    if not row: raise HTTPException(404,"Host not found.")
    db.delete(row); db.commit(); return {"deleted":True}

@app.get("/api/devices", response_model=list[DeviceOut])
def devices(db: Session = Depends(get_db)): return db.scalars(select(Device).order_by(Device.name)).all()

@app.post("/api/devices", response_model=DeviceOut, status_code=201)
def create_device(data: DeviceIn, db: Session = Depends(get_db)):
    row=Device(**data.model_dump(exclude={"ip_address"}),ip_address=safe_private_ip(data.ip_address))
    db.add(row)
    try: db.commit(); db.refresh(row)
    except IntegrityError: db.rollback(); raise HTTPException(409,"A device with this IP already exists.")
    return row

@app.put("/api/devices/{device_id}", response_model=DeviceOut)
def update_device(device_id: str, data: DeviceIn, db: Session = Depends(get_db)):
    row=db.get(Device,device_id)
    if not row: raise HTTPException(404,"Device not found.")
    for k,v in data.model_dump().items(): setattr(row,k,safe_private_ip(v) if k=="ip_address" else v)
    try: db.commit(); db.refresh(row)
    except IntegrityError: db.rollback(); raise HTTPException(409,"A device with this IP already exists.")
    return row

@app.post("/api/devices/{device_id}/authorize", response_model=DeviceOut)
def authorize_device(device_id: str, db: Session = Depends(get_db)):
    row=db.get(Device,device_id)
    if not row: raise HTTPException(404,"Device not found.")
    row.authorized=True; row.authorized_at=datetime.now(timezone.utc); db.commit(); db.refresh(row); return row

@app.post("/api/devices/{device_id}/revoke", response_model=DeviceOut)
def revoke_device(device_id: str, db: Session = Depends(get_db)):
    row=db.get(Device,device_id)
    if not row: raise HTTPException(404,"Device not found.")
    row.authorized=False; row.authorized_at=None; db.commit(); db.refresh(row); return row

@app.delete("/api/devices/{device_id}")
def delete_device(device_id: str, db: Session = Depends(get_db)):
    row=db.get(Device,device_id)
    if not row: raise HTTPException(404,"Device not found.")
    if db.scalar(select(Experiment).where(Experiment.destination_device_id==device_id)):
        raise HTTPException(409,"Device is referenced by an experiment. Delete those experiments first.")
    db.delete(row); db.commit(); return {"deleted":True}

@app.get("/api/scenarios")
def scenarios(db: Session = Depends(get_db)):
    return [dict(id=x.id,name=x.name,description=x.description,protocol=x.protocol,safety=x.safety,enabled=x.enabled) for x in db.scalars(select(Scenario)).all()]

@app.get("/api/experiments", response_model=list[ExperimentOut])
def experiments(db: Session = Depends(get_db)): return db.scalars(select(Experiment).order_by(Experiment.created_at.desc())).all()

@app.post("/api/experiments", response_model=ExperimentOut, status_code=201)
def create_experiment(data: ExperimentIn, db: Session = Depends(get_db)):
    if not db.get(Scenario,data.scenario_id): raise HTTPException(404,"Scenario not found.")
    device=db.get(Device,data.destination_device_id)
    if not device: raise HTTPException(404,"Destination device not found.")
    if not device.authorized: raise HTTPException(403,"Destination device must be explicitly authorized first.")
    row=Experiment(**data.model_dump(),status="Ready")
    db.add(row); db.commit(); db.refresh(row); return row

@app.get("/api/experiments/{experiment_id}", response_model=ExperimentOut)
def get_experiment(experiment_id: str, db: Session = Depends(get_db)):
    row=db.get(Experiment,experiment_id)
    if not row: raise HTTPException(404,"Experiment not found.")
    return row

@app.put("/api/experiments/{experiment_id}", response_model=ExperimentOut)
def update_experiment(experiment_id: str, data: ExperimentIn, db: Session = Depends(get_db)):
    row=db.get(Experiment,experiment_id)
    if not row: raise HTTPException(404,"Experiment not found.")
    if row.status not in ("Draft","Ready"): raise HTTPException(409,"Only draft or ready experiments can be edited.")
    device=db.get(Device,data.destination_device_id)
    if not device or not device.authorized: raise HTTPException(403,"Choose an authorized destination device.")
    if not db.get(Scenario,data.scenario_id): raise HTTPException(404,"Scenario not found.")
    for k,v in data.model_dump().items(): setattr(row,k,v)
    row.status="Ready"; db.commit(); db.refresh(row); return row

@app.delete("/api/experiments/{experiment_id}")
def delete_experiment(experiment_id: str, db: Session = Depends(get_db)):
    row=db.get(Experiment,experiment_id)
    if not row: raise HTTPException(404,"Experiment not found.")
    if row.status=="Simulated": raise HTTPException(409,"Completed experiment records are retained for audit.")
    db.delete(row); db.commit(); return {"deleted":True}

@app.post("/api/experiments/{experiment_id}/start", response_model=ExperimentOut)
def start_experiment(experiment_id: str, db: Session = Depends(get_db)):
    row=db.get(Experiment,experiment_id)
    if not row: raise HTTPException(404,"Experiment not found.")
    if row.status not in ("Ready","Draft"): raise HTTPException(409,"Experiment is not ready to start.")
    device=db.get(Device,row.destination_device_id)
    if not device or not device.authorized: raise HTTPException(403,"Destination authorization is missing or revoked.")
    row.status="Simulated"
    row.simulated_packets=random.randint(250,2500)*row.host_count
    db.commit(); db.refresh(row); return row

@app.post("/api/experiments/{experiment_id}/stop", response_model=ExperimentOut)
def stop_experiment(experiment_id: str, db: Session = Depends(get_db)):
    row=db.get(Experiment,experiment_id)
    if not row: raise HTTPException(404,"Experiment not found.")
    if row.status not in ("Ready","Draft"): raise HTTPException(409,"Only ready experiments can be cancelled in Phase 1.")
    row.status="Cancelled"; db.commit(); db.refresh(row); return row

@app.get("/api/analytics/overview")
def analytics_overview(db: Session = Depends(get_db)):
    return {"hosts_total":db.query(Host).count(),"hosts_active":db.query(Host).filter(Host.enabled==True).count(),
            "devices_total":db.query(Device).count(),"devices_authorized":db.query(Device).filter(Device.authorized==True).count(),
            "experiments_total":db.query(Experiment).count(),"experiments_simulated":db.query(Experiment).filter(Experiment.status=="Simulated").count(),
            "packets":sum(x.simulated_packets for x in db.query(Experiment).all()),"mode":"SIMULATED DEMO DATA"}

@app.get("/api/analytics/traffic")
def analytics_traffic():
    return {"mode":"SIMULATED DEMO DATA","series":[{"time":f"T-{i*5}m","pps":random.randint(40,220),"bps":random.randint(8000,65000)} for i in range(12)],
            "protocols":[{"name":"ICMP","value":28},{"name":"TCP","value":34},{"name":"UDP","value":20},{"name":"DNS","value":10},{"name":"HTTP","value":8}]}

@app.websocket("/ws/analytics")
async def websocket_analytics(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            await ws.send_json({"mode":"SIMULATED DEMO DATA","pps":random.randint(40,220),"bps":random.randint(8000,65000),
                                "flows":random.randint(5,45),"timestamp":datetime.now(timezone.utc).isoformat()})
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass

