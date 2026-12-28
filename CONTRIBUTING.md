# Contributing

This repository contains multiple network simulation prototypes. Changes must preserve the boundaries and documented behaviour of each project.

## Before editing

- Read the root README and the README in the affected project directory.
- Identify whether the change affects synthetic simulation, real bounded target checks, or future integration design.
- Avoid copying one project's assumptions or configuration into another without an explicit integration plan.

## Safety requirements

- Preserve private-address validation, target allowlisting, rate and duration limits, event caps, stop controls, and audit behaviour.
- Do not add arbitrary destination input, source spoofing, broad scanning, packet flooding, or automatic discovery.
- Keep synthetic analytics visibly labelled as simulated.
- Do not claim SNA visibility or NetFlow/IPFIX delivery without a verified monitored path and evidence.
- Use only lab systems and networks that are owned or explicitly authorized.

## Validation

Run the tests and checks documented by the affected project. State which prototype was tested and whether the checks were unit, integration, or live-network tests. Never present a synthetic replay as a live network test.

## Pull requests

Explain the affected directory, safety impact, changed limits, tests run, and any limitations that remain.
