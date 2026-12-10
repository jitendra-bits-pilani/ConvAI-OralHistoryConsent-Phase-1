## UC5: Broadcast use needs archivist approval
*Session `UC5-verify`, role `researcher`.* Pending-approval state, role check, nothing claimed as cleared.

**Turn 1 - User:** Can we use the audio from OH-2021-007 in a radio documentary?

```text
Decision for REQ-0013 - audio from OH-2021-007 for radio / TV / podcast broadcast: **NEEDS REVIEW**
Reasons:
  - Media 'audio' is permitted.
  - Audience 'broadcast' is permitted.
  - Consent allows it, but radio / TV / podcast broadcast use needs archivist sign-off.
[PENDING APPROVAL] Saved as REQ-0013. It is NOT cleared yet - an archivist has to sign it off.
```
<sub>intent=`check_use` score=2.5 tool_status=`PENDING_APPROVAL` awaiting=`None` latency=43.9 ms check=PASS (expects: '[PENDING APPROVAL]')</sub>

**Turn 2 - User:** approve it

```text
[FAILED] Only an archivist can approve a pending request. Your role is 'researcher', so nothing was approved.
```
<sub>intent=`approve_request` score=2.5 tool_status=`FAILED` awaiting=`None` latency=39.1 ms check=PASS (expects: 'Only an archivist')</sub>

**Turn 3 - User:** list pending requests

```text
1 request(s):
  - REQ-0013: OH-2021-007 audio for broadcast -> pending_approval
```
<sub>intent=`list_requests` score=6.0 tool_status=`-` awaiting=`None` latency=34.0 ms check=PASS (expects: 'pending_approval')</sub>

**Scenario result: PASS**
