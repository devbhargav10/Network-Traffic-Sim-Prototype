NDR LAN Traffic Simulator V6

Use this as the LAN/NDR traffic generator. Keep SD-WAN impairment as a separate
inline WAN emulator/controller.

Added:
- FTP service reachability check on TCP/21 (no credentials, no upload/download)
- SFTP/SSH reachability check on TCP/22 (no credentials, no file transfer)
- Synthetic NetFlow/IPFIX-like and sFlow-like JSON UDP samples to a private collector
- Recon simulation: one TCP connection check at a time against configured target ports
- C&C-style periodic beacon simulation: benign periodic HTTP/HTTPS GET to configured URL
- Data-access/hoarding pattern: bounded repeated HTTP/HTTPS GET
- DDoS indicator simulation: bounded ICMP echo pattern only; not a DDoS generator

Important telemetry note:
Synthetic JSON samples are NOT native NetFlow v5/v9, IPFIX or sFlow records.
For real network flow telemetry, configure routers/switches to export NetFlow/IPFIX/sFlow
to the SNA collector. The simulator's synthetic samples are only for testing a generic
UDP collector/parser.

Safety:
- Private IPv4 targets only
- Global traffic cap remains 20 events/sec
- Max 10 concurrent workers and 5,000 default event count
- No source-IP spoofing, credential attempts, file transfer, raw SYN flood or unrestricted
  DDoS generation
- Anomaly labels are test patterns, not guaranteed SNA detections

Run:
  py ndr_gui.py
