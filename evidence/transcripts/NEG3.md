## NEG3: Withdrawn and missing consent
*Session `NEG3-verify`, role `researcher`.* Hard denials with reasons.

**Turn 1 - User:** Can I use OH-2018-002 transcript, 20 words, for research?

```text
Decision for REQ-0015 - 20-word transcript quote from OH-2018-002 for academic research: **DENIED**
Reasons:
  - Consent was withdrawn (version 2, effective 2024-05-02). Note: Family withdrew consent after narrator passed away.
What you can do:
  - Withdrawn interviews cannot be used for any new purpose.
[EXECUTED] Decision saved to the clearance register as REQ-0015 (checked against consent v2).
```
<sub>intent=`check_use` score=2.5 tool_status=`EXECUTED` awaiting=`None` latency=48.8 ms check=PASS (expects: 'Consent was withdrawn')</sub>

**Turn 2 - User:** Can I use OH-2017-009 audio for research?

```text
Decision for REQ-0016 - audio from OH-2017-009 for academic research: **DENIED**
Reasons:
  - No consent form is on file for this interview, so no use can be cleared.
What you can do:
  - Contact the archive team to trace or re-collect the release form.
[EXECUTED] Decision saved to the clearance register as REQ-0016 (no consent form on file).
```
<sub>intent=`check_use` score=2.5 tool_status=`EXECUTED` awaiting=`None` latency=48.1 ms check=PASS (expects: 'No consent form')</sub>

**Scenario result: PASS**
