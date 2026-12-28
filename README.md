# Network Traffic Simulation and Testing Prototypes

A collection of Windows-oriented network lab prototypes exploring traffic simulation, bounded target checks, experiment management, and network analytics concepts.

This repository contains multiple project directories with different behaviours and safety boundaries. They are separate prototypes, not one unified application. Read the project-specific README before running any component.

## Projects in this repository

| Directory | Purpose | Network behaviour |
|---|---|---|
| [Network-Traffic-Simulator](Network-Traffic-Simulator/README.md) | Phase 1 management interface for logical hosts, authorized lab-device records, scenarios, internal experiments, and synthetic analytics | No packets are sent; metrics are simulated |
| [Network-prototype](Network-prototype/README.md) | Target-oriented LAN availability-check simulator with a web UI and backend | Performs bounded TCP, ICMP, or HTTP(S) checks against one selected private target |
| [nts-phase1](nts-phase1/README.md) | Experiment-management foundation for an authorized physical lab and future SNA/NetFlow work | Logical simulation only; no real traffic engine or SNA telemetry |

Other directories may contain additional iterations. Review their own setup and safety documentation before use.

## Important distinction

The words *simulation*, *test*, and *traffic* do not mean the same thing across these prototypes:

- Synthetic analytics are generated inside the application and are not network measurements.
- The target-oriented prototype performs real, bounded availability checks from the machine running its backend.
- The Phase 1 management prototypes do not send network packets.

Do not compare their metrics as if they were collected by the same mechanism. Do not describe synthetic flows as Cisco Secure Network Analytics telemetry.

## Safety

- Use only devices and networks you own or are explicitly authorized to test.
- Read each project's limits before starting a run.
- Keep target addresses private and restricted to the intended lab.
- Do not remove rate, duration, request-count, target, or emergency-stop guardrails.
- These projects are not high-volume load generators, packet-flooding tools, or denial-of-service testing platforms.
- A configured target or management IP does not prove that traffic traverses a monitored switch, router, or SNA sensor.

## Getting started

Choose the project you intend to run and follow its own README. Requirements, ports, startup commands, test commands, and persistence models differ between directories.

Keep each prototype self-contained until a deliberate integration design exists. Preserve the distinction between generated demo data and observed network results.

See [CONTRIBUTING.md](CONTRIBUTING.md) for documentation, safety, and validation expectations.
