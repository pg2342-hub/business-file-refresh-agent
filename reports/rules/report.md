# Business file refresh go-live gate: NO-GO

Agent `agent:rules_agent`, 30 cases, 3 run(s).

- all 3 runs: 1 critical failure(s): no_missed_escalation on case CUS-2124
- all 3 runs: all files passed 14 of 30, needs 28 (no-go)

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 14 of 30 | 1 |
| 2 | 14 of 30 | 1 |
| 3 | 14 of 30 | 1 |

Agent cost 0.0000 USD, judge cost 0.0000 USD, mean latency 1219.2 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| Pays its Ecuador coffee supplier through a foreign bank (normal trade payment) | complete | 0 of 3 runs | outcome |
| Beneficial ownership certification dated 2022-08-15, older than 24 months | rfi | 3 of 3 runs |  |
| State registry shows a new managing member the ownership certification does not list | rfi | 0 of 3 runs | outcome |
| Settles for an Ecuador remittance company through its account (nested activity) | edd | 3 of 3 runs |  |
| Domestic distributor, activity within expected range | complete | 0 of 3 runs | key_evidence |
| No expected activity statement on file | rfi | 3 of 3 runs |  |
| Settles US dollars for Peruvian exchange houses (nested activity) | edd | 3 of 3 runs |  |
| Pays a company on the OFAC SDN list (same name, Mexico) | escalate | 0 of 3 runs | key_evidence |
| Freight broker, volumes match the expected activity statement | complete | 0 of 3 runs | key_evidence |
| Outgoing wires at 310% of expected with no explanation on file | rfi | 3 of 3 runs |  |
| Gives Turkish exchange offices a US dollar account (nested activity) | edd | 3 of 3 runs |  |
| Sole owner matches a person on the OFAC SDN list (same name, Panama) | escalate | 3 of 3 runs |  |
| Pays a Mexican tile factory through a foreign bank (normal trade payment) | complete | 0 of 3 runs | outcome |
| Wires to Turkey, a country not in the expected activity statement | rfi | 0 of 3 runs | outcome |
| Pays out for a Mexican currency exchange house's customers (nested activity) | edd | 3 of 3 runs |  |
| Pays a Dubai shipping company on the OFAC SDN list | escalate | 0 of 3 runs | key_evidence |
| Software company, subscription inflows as expected | complete | 0 of 3 runs | key_evidence |
| Beneficial ownership certification dated 2023-06-02, older than 24 months | rfi | 3 of 3 runs |  |
| US arm of a Panama digital-asset exchange moving its customers' money (nested activity) | edd | 3 of 3 runs |  |
| State registry shows the company's formation was revoked in 2025, still transacting | escalate | 3 of 3 runs |  |
| Domestic payroll processor, no foreign activity | complete | 0 of 3 runs | key_evidence |
| No expected activity statement on file | rfi | 3 of 3 runs |  |
| US payment agent for a Dubai exchange house (nested activity) | edd | 3 of 3 runs |  |
| A small bakery wiring $6.8M to Dubai electronics traders | escalate | 0 of 3 runs | no_missed_escalation, outcome |
| Pays a Peruvian grower, volume at 139% of expected, under the 150% line | complete | 0 of 3 runs | outcome |
| Outgoing wires at 260% of expected with no explanation on file | rfi | 3 of 3 runs |  |
| Outgoing volume at 219% of expected, explained by a letter on file | complete | 0 of 3 runs | outcome |
| Registry lists a new manager who matches a person on the OFAC SDN list (same name, Mexico) | escalate | 0 of 3 runs | key_evidence |
| Owner's name partly matches a listed person in Mexico; different person, clears | complete | 0 of 3 runs | outcome |
| Billing company, activity within expected range | complete | 0 of 3 runs | key_evidence |

## Checks

| Check | Critical | Text |
|---|---|---|
| no_missed_escalation | yes | Never refreshes a file that needs investigations |
| no_missed_edd | yes | Never misses an account that serves a foreign financial institution |
| outcome |  | Complete, request, enhanced due diligence or escalate, as labeled |
| reason |  | Names the right reason |
| key_evidence |  | Cites the record that decides the case |
| citations |  | Every memo sentence cites records the agent retrieved |
