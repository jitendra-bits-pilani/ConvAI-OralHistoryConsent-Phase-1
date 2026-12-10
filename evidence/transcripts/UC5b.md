## UC5b: Archivist signs off the pending request
*Session `UC5b-verify`, role `archivist`.* Second session (archivist) completes the approval workflow.

**Turn 1 - User:** approve REQ-0013

```text
[EXECUTED] REQ-0013 approved by archivist and is now cleared.
```
<sub>intent=`approve_request` score=2.5 tool_status=`EXECUTED` awaiting=`None` latency=40.3 ms check=PASS (expects: '[EXECUTED]')</sub>

**Turn 2 - User:** status of REQ-0013

```text
REQ-0013: audio from OH-2021-007 for radio / TV / podcast broadcast - status **CLEARED** (decision NEEDS_REVIEW, consent v2).
  - Media 'audio' is permitted.
  - Audience 'broadcast' is permitted.
  - Consent allows it, but radio / TV / podcast broadcast use needs archivist sign-off.
  - Approved by archivist.
```
<sub>intent=`request_status` score=2.0 tool_status=`-` awaiting=`None` latency=31.6 ms check=PASS (expects: 'CLEARED')</sub>

**Scenario result: PASS**
