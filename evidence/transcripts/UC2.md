## UC2: Ambiguous narrator reference and ambiguous media
*Session `UC2-verify`, role `curator`.* Clarification questions for ambiguous narrator and for 'clip'.

**Turn 1 - User:** Can I use Meera's interview for a museum exhibition?

```text
Meera Kulkarni has 2 interviews in the archive: OH-2019-003 - "The 1982 mill strike"; OH-2020-011 - "Starting a women's cooperative bank". Which one do you mean?
```
<sub>intent=`check_use` score=2.5 tool_status=`-` awaiting=`interview_choice` latency=32.0 ms check=PASS (expects: 'Which one do you mean')</sub>

**Turn 2 - User:** the 2019 one

```text
Which material do you want to use - audio, video, a transcript quote, or a photo?
```
<sub>intent=`unknown` score=0.0 tool_status=`-` awaiting=`media` latency=31.9 ms check=PASS (expects: 'audio, video, a transcript quote, or a photo')</sub>

**Turn 3 - User:** an audio clip

```text
Decision for REQ-0007 - audio from OH-2019-003 for museum exhibition: **APPROVED**
Reasons:
  - Media 'audio' is permitted.
  - Audience 'exhibition' is permitted.
[EXECUTED] Decision saved to the clearance register as REQ-0007 (checked against consent v1).
```
<sub>intent=`unknown` score=0.0 tool_status=`EXECUTED` awaiting=`None` latency=48.2 ms check=PASS (expects: 'APPROVED')</sub>

**Turn 4 - User:** Is it ok to use a clip from OH-2020-011 in a lecture?

```text
Is that an audio clip or a video clip?
```
<sub>intent=`check_use` score=2.5 tool_status=`-` awaiting=`media` latency=34.6 ms check=PASS (expects: 'audio clip or a video clip')</sub>

**Turn 5 - User:** video

```text
Decision for REQ-0008 - video from OH-2020-011 for teaching / classroom: **APPROVED WITH CONDITIONS**
Reasons:
  - Media 'video' is permitted.
  - Audience 'education' is permitted.
Conditions you must follow:
  - Credit the narrator by pseudonym only.
[EXECUTED] Decision saved to the clearance register as REQ-0008 (checked against consent v1).
```
<sub>intent=`unknown` score=0.0 tool_status=`EXECUTED` awaiting=`None` latency=43.3 ms check=PASS (expects: 'APPROVED WITH CONDITIONS')</sub>

**Scenario result: PASS**
