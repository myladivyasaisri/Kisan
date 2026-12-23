import assert from "node:assert/strict";
import test from "node:test";
import { createSpeechTurnManager, isLikelyAiSelfEcho } from "./voiceTurnManager.js";

function createFakeClock() {
  let now = 0;
  let nextId = 1;
  const timers = new Map();

  const setTimer = (fn, delay) => {
    const id = nextId++;
    timers.set(id, { id, fn, runAt: now + delay });
    return id;
  };
  const clearTimer = (id) => {
    timers.delete(id);
  };
  const advance = (ms) => {
    const target = now + ms;
    while (true) {
      let earliest = null;
      for (const t of timers.values()) {
        if (t.runAt <= target && (!earliest || t.runAt < earliest.runAt)) {
          earliest = t;
        }
      }
      if (!earliest) break;
      timers.delete(earliest.id);
      now = earliest.runAt;
      earliest.fn();
    }
    now = target;
  };

  return { setTimer, clearTimer, advance };
}

test("1 & 5: waits full 3500ms after short sentence before finalizing once", () => {
  const clock = createFakeClock();
  const completed = [];
  const mgr = createSpeechTurnManager({
    silenceAfterSpeechMs: 3500,
    noSpeechTimeoutMs: 10000,
    onComplete: (txt) => completed.push(txt),
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  mgr.start();
  mgr.onSpeechResult({ transcript: "Nenu 50 quintals carrot", isFinal: true });
  clock.advance(2900);
  assert.equal(completed.length, 0, "Must not submit before 3.5s silence");
  clock.advance(700);
  assert.deepEqual(completed, ["Nenu 50 quintals carrot"]);
});

test("2, 3, 4 & 9: survives 1s & 2s pauses and browser STT disconnect while continuing sentence", () => {
  const clock = createFakeClock();
  const completed = [];
  let restarts = 0;

  const mgr = createSpeechTurnManager({
    silenceAfterSpeechMs: 3500,
    noSpeechTimeoutMs: 10000,
    onComplete: (txt) => completed.push(txt),
    onRequestRestart: () => {
      restarts += 1;
    },
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  mgr.start();
  // Chunk 1 spoken
  mgr.onSpeechResult({ transcript: "Nenu Andhra Pradesh lo", isFinal: true });
  // Pause 1 second + browser fires onend prematurely
  clock.advance(1000);
  mgr.onRecognitionEnd({ delayMs: 100 });
  clock.advance(150);
  assert.equal(restarts, 1, "Must silently restart recognizer during pause");
  assert.equal(completed.length, 0, "Must not answer after 1s pause");

  // Chunk 2 after 2-second pause resets timer to 3500ms
  clock.advance(1000);
  mgr.onVadSpeechDetected();
  mgr.onSpeechResult({ transcript: "Pedakakani nunchi carrots", isFinal: false });
  clock.advance(2000);
  assert.equal(completed.length, 0, "Pause of 2s must not trigger finalization");

  // Final chunk spoken -> waits full 3500ms after finishing
  mgr.onSpeechResult({ transcript: "Pedakakani nunchi carrots pandinchanu", isFinal: true });
  clock.advance(3400);
  assert.equal(completed.length, 0);
  clock.advance(200);
  assert.deepEqual(completed, ["Nenu Andhra Pradesh lo Pedakakani nunchi carrots pandinchanu"]);

  // Duplicate onRecognitionEnd or late events never duplicate answer
  mgr.onRecognitionEnd({ delayMs: 100 });
  clock.advance(5000);
  assert.equal(completed.length, 1);
});

test("6: ignores accidental AI self-recognition echo", () => {
  const aiLine = "మీరు ఏ పంట పండించారు, ఎంత పరిమాణంలో పండించారు, ఎక్కడ ఉన్నారు?";
  assert.equal(isLikelyAiSelfEcho("మీరు ఏ పంట పండించారు ఎంత పరిమాణంలో", aiLine), true);
  assert.equal(isLikelyAiSelfEcho("నేను క్యారెట్ పండించాను", aiLine), false);

  const clock = createFakeClock();
  const completed = [];
  const mgr = createSpeechTurnManager({
    silenceAfterSpeechMs: 3500,
    noSpeechTimeoutMs: 10000,
    lastAiPrompt: aiLine,
    onComplete: (txt) => completed.push(txt),
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });
  mgr.start();
  mgr.onSpeechResult({ transcript: "మీరు ఏ పంట పండించారు ఎంత పరిమాణంలో", isFinal: true });
  clock.advance(4000);
  assert.equal(completed.length, 0);
});

test("7 & 8: no response triggers onNoSpeech at 10s without fabricating YES/NO", () => {
  const clock = createFakeClock();
  const completed = [];
  let noSpeechCount = 0;

  const mgr = createSpeechTurnManager({
    silenceAfterSpeechMs: 3500,
    noSpeechTimeoutMs: 10000,
    onComplete: (txt) => completed.push(txt),
    onNoSpeech: () => {
      noSpeechCount += 1;
    },
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });
  mgr.start();
  clock.advance(9900);
  assert.equal(noSpeechCount, 0);
  clock.advance(200);
  assert.equal(noSpeechCount, 1);
  assert.equal(completed.length, 0);
});

