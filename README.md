# Ark Secure Core

[Español](README.es.md)

[![CI](https://github.com/AleReyes77/ark-secure-core/actions/workflows/ci.yml/badge.svg)](https://github.com/AleReyes77/ark-secure-core/actions/workflows/ci.yml)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-1c7da1)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-1c7da1)

Ark takes evidence from the browser, the network, the application and Linux, links it into one graph, and then **tests which
links are causes**. It replays the incident in clean, sealed cells, removes one step at a time, and watches what disappears
in the other layers. What it cannot prove, it says it cannot prove.

![Evidence graph of the demo case: six steps across browser, network, server, identity and system lanes, ending in one confirmed finding](docs/imagenes/investigacion.png)

> **Status:** research prototype (0.1.0). Active experiments only run against the bundled lab. The interface and the code
> comments are in Spanish.

## The question it answers

> A role was revoked, and two milliseconds later the operating system ran an export. Did one thing lead to the other, or did
> they just happen close together?

Every link carries one of five levels of certainty, and only the top one is called a cause:

| Level | What it takes |
|---|---|
| **Demonstrated** | In the replica, removing the first event made the second one disappear, every time (Fisher's exact test, p ≤ 0.05) |
| **Recorded mechanism** | A record ties them together: same request id, same thread during the request, parent and child process |
| **Shared data** | Same session, account or connection |
| **Proximity only** | They happened close in time. Nothing else is known |
| **Refuted** | In the replica, the second event happened anyway without the first |

## Quick start

You need Linux or WSL with Python 3.12+, Node.js 24 and `bubblewrap` (`sudo apt install bubblewrap`).

On Ubuntu 26.04 the AppArmor profile `bwrap-userns-restrict` blocks packet capture inside the cell. Ark still works, without that
layer, and the case says so. WSL is not affected.

```bash
bash scripts/preparar.sh
~/.venvs/ark/bin/ark servir
```

Open the address it prints and press **Crear caso de demostración**. In about ten seconds it triggers a real authorization
flaw in the lab, investigates it and proves its cause. In VS Code on Windows, F5 does the same.

With Docker and PostgreSQL: `ARK_DB_CLAVE=a-long-password docker compose up --build`. The access key is in
`docker compose logs ark`.

## Eight modules

| Module | Code |
|---|---|
| WebFlow: HTTP, sessions, identity comparison | `collectors/http.py`, `collectors/burp_import.py`, `analyzers/web_security.py` |
| Packet Forensics: PCAP and Zeek | `collectors/network.py`, `analyzers/network_forensics.py` |
| Linux Watch: auditd, accounts, groups, sudo, SUID, SSH | `collectors/linux.py`, `analyzers/linux_security.py` |
| Identity Graph: roles, sessions, stale privileges | `analyzers/identity.py` |
| Causal Engine: correlation, hypotheses, verdicts, gaps | `core/correlation.py`, `core/causal_engine.py` |
| Evidence Vault: SHA-256, chained log | `core/evidence.py`, `core/storage.py` |
| Replay Lab: sealed cells, minimal sequence, regression test | `replay/` |
| Security Intelligence: reports | `reporting/report.py` |

It reads HAR (browsers and Playwright), Burp Suite XML, JSON application logs, Nginx and Apache access logs, PCAP, Zeek
`conn.log` in JSON, and `audit.log`.

## Measured results

Five lab scenarios whose causes are known in advance. Each method names the steps it believes caused the failure:

| Method | Precision | Recall |
|---|---|---|
| Proximity in time | 0.60 | 1.00 |
| Shared data and recorded mechanisms | 0.71 | 1.00 |
| **Experiment** | **1.00** | **1.00** |

This is a small benchmark written by the same author as the engine, on a deterministic lab. It shows that the method works
there, not that it works everywhere. Reproduce it with `ark medir`. Details and limits:
[method and results](docs/research/metodo-y-resultados.md).

## Prior work

Causal inference by perturbing inputs (LDX, MCI), minimizing a failing input (delta debugging) and joining application logs
with system audit (OmegaLog, ALchemist) already exist. Ark does not claim them. What it explores is using them together on
web and identity steps, with explicit verdicts and explicit gaps. See the [comparison](docs/research/anterioridades.md).

## Documentation

In Spanish: [architecture](docs/architecture/arquitectura.md), [threat model](docs/threat-model/modelo-de-amenazas.md),
[decisions](docs/decisions/decisiones.md), [security policy](SECURITY.md).

Use it only on systems you own or have written permission to test.

## License

[AGPL-3.0](LICENSE). Copyright © 2026 Alejandro Reyes.
