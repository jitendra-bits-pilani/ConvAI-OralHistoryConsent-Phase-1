## UC3: Consent withdrawal and respecting it in later requests
*Session `UC3-verify`, role `archivist`.* Confirmation before a state change, versioned consent, revocation of earlier clearance.

**Turn 1 - User:** Show the consent for Joseph's interview

```text
OH-2021-007 - "Rebuilding after the 2004 tsunami" (narrator: Joseph DSouza, recorded 2021-11-20).
Current consent: version 1 (active)
  - Media: audio, transcript, photo
  - Audiences: academic research, teaching / classroom, museum exhibition, public website / online, radio / TV / podcast broadcast
  - Quotation: extended quotes up to 150 words
  - Attribution: named
```
<sub>intent=`consent_info` score=3.5 tool_status=`-` awaiting=`None` latency=35.3 ms check=PASS (expects: 'Current consent: version 1')</sub>

**Turn 2 - User:** The narrator has withdrawn consent for the public website

```text
(Using OH-2021-007 from earlier in our conversation.) Please confirm: record that the narrator of OH-2021-007 withdraws consent for public website / online? Any earlier clearances that depend on it will be revoked. (yes / no)
```
<sub>intent=`withdraw_consent` score=3.0 tool_status=`-` awaiting=`confirm_withdrawal` latency=39.2 ms check=PASS (expects: 'Please confirm')</sub>

**Turn 3 - User:** yes

```text
[EXECUTED] Consent version 2 saved for OH-2021-007 (partial withdrawal (audiences: public_web)).
[EXECUTED] Revoked earlier clearance(s) that relied on it: REQ-0001.
From now on, any new request that needs the withdrawn permission will be denied.
```
<sub>intent=`confirm_yes` score=3.0 tool_status=`EXECUTED` awaiting=`None` latency=40.6 ms check=PASS (expects: '[EXECUTED]')</sub>

**Turn 4 - User:** Can I quote 60 words from it on our website?

```text
Decision for REQ-0009 - 60-word transcript quote from OH-2021-007 for public website / online: **DENIED**
Reasons:
  - Use for public website / online was withdrawn by the narrator in consent version 2 (2026-12-05).
[EXECUTED] Decision saved to the clearance register as REQ-0009 (checked against consent v2).
```
<sub>intent=`check_use` score=2.5 tool_status=`EXECUTED` awaiting=`None` latency=43.7 ms check=PASS (expects: 'withdrawn by the narrator')</sub>

**Turn 5 - User:** what about for a class?

```text
(Keeping the other details from your last request.) Decision for REQ-0010 - 60-word transcript quote from OH-2021-007 for teaching / classroom: **APPROVED**
Reasons:
  - Media 'transcript' is permitted.
  - Audience 'education' is permitted.
  - Quote length 60 words is within the 150-word limit.
[EXECUTED] Decision saved to the clearance register as REQ-0010 (checked against consent v2).
```
<sub>intent=`check_followup` score=3.0 tool_status=`EXECUTED` awaiting=`None` latency=47.9 ms check=PASS (expects: 'APPROVED')</sub>

**Turn 6 - User:** status of REQ-0001

```text
REQ-0001: 60-word transcript quote from OH-2021-007 for public website / online, credited named, use date 2025-01-10 - status **REVOKED** (decision APPROVED, consent v1).
  - All consent checks passed (v1).
  - Revoked after consent v2: Use for public website / online was withdrawn by the narrator in consent version 2 (2026-12-05).
```
<sub>intent=`request_status` score=2.0 tool_status=`-` awaiting=`None` latency=35.6 ms check=PASS (expects: 'REVOKED')</sub>

**Scenario result: PASS**
