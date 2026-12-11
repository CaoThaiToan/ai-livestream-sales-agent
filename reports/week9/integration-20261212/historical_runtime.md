# Dec7 user confirmation and historical runtime evidence

The user stated on **2026-12-07 that all seven manual steps passed**, and reported
hearing the TikTok response for the same request. This is **user attestation on
115c04e / technical-fixture graph `efa506207cc018ee00d964d0dd4a4fe74e3a9bce87fd0a6e64578315a928b957`**.
It is retained as reported, rather than marked failed because supporting files
were not supplied. It does not establish acceptance of the reviewed `4fd24de8…`
graph. The [machine record](historical_runtime.json) includes all seven step
indices as user_reported_pass; detailed individual results were not supplied.

| Evidence | Safe observation / limit |
|---|---|
| Historical native dispatcher | 600s configured limit,7 captures,6 historical not_sent,1 admitted/accepted,stop duration,cleanup ok,evidence_failed false |
| Dispatcher private evidence |294912 bytes,SHA256 `c3ab2cfb515f7232ee568dfdab9ad73335c6b2501681b72aa84a8a2c0f128236`; original summary timestamp `2026-12-06T19:00:38.743615+00:00` (Dec7 local) |
| One native TikTok receipt | graph/matched/ok,SP001,same-request,persistence written,evidence_recorded true; receipt SHA256 `fdcf3ce9414122be259fff2a8b73e81af629d753bbf169cda06eaf0a63751ecc` |
| Other receipt groups |2 simulated graph/matched/ok/written; never counted as native LIVE |
| Audio | user reported hearing; retained receipt itself says speech_delivery not_observed, so receipt alone does not prove playback/full heard speech |
| Step7/two soaks/12 timings/demos | user reported completion; per-session duration/logs,numeric timing samples and video files not supplied; no agent measurements or fabricated statistics |

The aggregate is a redaction supplied from an existing inventory, not a new
capture or provider execution. Private raw IDs,text,person identity,request IDs,
keys and receipt/query bodies remain outside public Git. Original private bytes
were not copied into this report. A hash permits later identity comparison; it
does not make private evidence publicly available. Original receipt source pins
are in the JSON and differ from the reviewed pack policy pin.

A new same-request native TikTok→reviewed graph receipt→Gemini→Viettel hn-leyen→
full heard wav2lip256_avatar1 run is still required after the graph switch.
No numeric latency,soak duration,video or new human signoff is inferred here.
