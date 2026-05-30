# Reference — Ethics, Privacy & Safety

Neural data is among the most sensitive data a person can produce. It can reveal
cognitive state, emotion, health conditions, and — increasingly — intent. A robot
that reads and adapts to someone's brain carries obligations beyond ordinary
software. Follow these before and while building anything in this module.

---

## Consent (non-negotiable)

- **Informed, explicit, specific consent** before any recording. The user must
  know: what is recorded, what it's used for, where it's stored, who can see it,
  and how long it's kept.
- **Ongoing and revocable.** Consent to one session isn't consent forever. The
  user can withdraw at any time, and existing data must be deletable on request.
- **No covert monitoring, ever.** A robot adapting to someone's brain state
  without their knowledge is a serious ethical (and likely legal) violation.
- **Capacity matters.** Extra care for children, patients, or anyone who may not
  fully understand or freely consent. Surrogate consent + assent where relevant.

---

## A hard off-switch

- The user can **stop EEG use instantly** — a physical control and/or a spoken
  command the robot always honors.
- When EEG is off, the robot must **function normally** without it (graceful
  degradation), so turning it off is never penalized.
- Make the **current state visible**: the user should always be able to tell
  whether their brain is being monitored.

---

## Privacy & data handling

- **Process on-device.** A Jetson-class brain means neural data never has to
  leave the robot. Default to local; don't ship raw EEG to a cloud.
- **Encrypt at rest and in transit.** Treat recordings like medical data.
- **Minimize.** Keep only what you need, for as long as you need it. Prefer
  computing state on the fly to storing raw streams.
- **Access control.** Restrict who/what can read recordings and derived states.
- **De-identify** stored data where possible; understand that EEG can itself be
  somewhat identifying.
- **No secondary use** without fresh consent (e.g., don't use adaptation data for
  profiling, advertising, or sharing).

---

## Accuracy, uncertainty & harm

- **State estimates are probabilistic and noisy.** Never make hard or
  consequential decisions from a single reading. Adapt gently; smooth over time.
- **Decoded "words" can be wrong.** Require a confidence threshold and an
  "unsure" outcome; **confirm via another modality** (voice/vision) before any
  action that matters. Never act confidently on a hallucinated thought.
- **Fail safe = no adaptation.** On poor signal quality (electrodes off, high
  artifact), drop the neural input and behave normally rather than acting on
  noise.
- **Don't over-claim.** Be honest with users about what the system can and can't
  infer. It is not reading their mind; it is estimating coarse states (and, if
  trained, a few practiced commands).

---

## Manipulation & autonomy

- A system that can **read** state and **influence** it (neurofeedback, tone,
  pacing) can help or manipulate. Design strictly in the **user's interest**, and
  be transparent about any attempt to shift their state.
- Preserve **user agency**: the human decides; the robot assists. Don't let
  "the EEG said so" override what the person actually wants or says.

---

## Medical & regulatory caution

- **Not a medical device.** Unless explicitly developed, validated, and approved
  as one, don't diagnose, treat, or make medical claims. EEG patterns can
  resemble clinical signals — resist the urge to interpret them medically.
- **Know your jurisdiction.** Health-data laws (e.g., GDPR special-category data,
  HIPAA-like regimes) may apply to neural recordings. Emerging **neurorights**
  laws (mental privacy, cognitive liberty, protection from neural manipulation)
  are arriving — track them.
- **Research ethics.** Studies on people generally require ethics-board/IRB
  approval and proper protocols.

---

## Security (it's also a safety issue)

- Neural data leaking is a privacy catastrophe; a compromised neuroadaptive loop
  could also be used to manipulate. Apply the project's security practices
  ([base guide 10](../../jetson-thor-robot-brain/10-security.md)): local‑only by
  default, encrypted storage, authenticated services, least privilege.

---

## A short checklist

- [ ] Explicit, informed, revocable consent obtained
- [ ] User knows when EEG is on; instant off-switch works; robot degrades gracefully
- [ ] Processing on-device; storage encrypted and minimized; access controlled
- [ ] Confidence thresholds + multimodal confirmation for any action
- [ ] Fails to "no adaptation" on bad signal
- [ ] No medical claims; jurisdiction/neurorights considered
- [ ] Designed transparently in the user's interest; agency preserved
