// Simulated caller for the Dograh widget: replaces the mic with scripted clips, takes turns by
// listening to the agent's audio, and records caller + agent into one file (POSTed to /upload).
(() => {
  const N_CLIPS = 8, SILENCE_MS = 2000, THRESH = 0.012;
  const ctx = new AudioContext();
  const mic = ctx.createMediaStreamDestination();
  const mix = ctx.createMediaStreamDestination();
  const log = (who, kind) => { window.__log.push({ t: +(ctx.currentTime).toFixed(3), who, kind }); console.log('[sim]', who, kind, ctx.currentTime.toFixed(2)); };
  window.__log = [];
  const clips = Promise.all([...Array(N_CLIPS)].map((_, i) =>
    fetch(`caller${i + 1}.wav`).then(r => r.arrayBuffer()).then(b => ctx.decodeAudioData(b))));

  navigator.mediaDevices.getUserMedia = async () => { await ctx.resume(); return mic.stream; };

  let analyser, rec, chunks = [];
  const Orig = window.RTCPeerConnection;
  window.RTCPeerConnection = function (...a) {
    const pc = new Orig(...a);
    pc.addEventListener('track', e => {
      if (e.track.kind !== 'audio' || analyser) return;
      const s = new MediaStream([e.track]);
      const el = new Audio(); el.srcObject = s; el.muted = true; el.play(); // Chrome only feeds WebAudio from a playing remote stream
      const src = ctx.createMediaStreamSource(s);
      analyser = ctx.createAnalyser(); analyser.fftSize = 1024;
      src.connect(analyser); src.connect(mix);
      rec = new MediaRecorder(mix.stream, { mimeType: 'audio/webm;codecs=opus' });
      rec.ondataavailable = ev => chunks.push(ev.data);
      rec.start(1000); log('sys', 'rec_start');
      turnLoop();
    });
    return pc;
  };
  window.RTCPeerConnection.prototype = Orig.prototype;

  // Start the call by itself once the widget has rendered its button.
  const tick = setInterval(() => {
    const b = [...document.querySelectorAll('#dograh-widget-root button')].find(x => /Talk to Agent/.test(x.innerText));
    if (b) { clearInterval(tick); setTimeout(() => b.click(), 1500); }
  }, 500);

  const level = () => { const d = new Float32Array(analyser.fftSize); analyser.getFloatTimeDomainData(d); return Math.sqrt(d.reduce((s, x) => s + x * x, 0) / d.length); };
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  async function waitAgentTurn(maxMs = 30000, silenceMs = SILENCE_MS) {
    let spoke = false, speaking = false, quietSince = null; const t0 = Date.now();
    while (Date.now() - t0 < maxMs) {
      const loud = level() > THRESH;
      if (loud && !speaking) { speaking = true; if (!spoke) log('agent', 'start'); spoke = true; quietSince = null; }
      if (!loud && speaking) { speaking = false; quietSince = Date.now(); }
      if (spoke && !speaking && quietSince && Date.now() - quietSince > silenceMs) { window.__log.push({ t: +(ctx.currentTime - silenceMs / 1000).toFixed(3), who: 'agent', kind: 'end' }); return true; }
      await sleep(40);
    }
    log('agent', 'timeout'); return spoke;
  }

  async function play(buf) {
    const s = ctx.createBufferSource(); s.buffer = buf; s.connect(mic); s.connect(mix);
    log('caller', 'start'); s.start();
    await new Promise(r => s.onended = r); log('caller', 'end');
  }

  async function turnLoop() {
    const bufs = await clips;
    await waitAgentTurn(30000, 1000); // greeting: Dograh nudges after 3 s of post-greeting silence
    for (const [i, b] of bufs.entries()) { if (i) await sleep(400); await play(b); await waitAgentTurn(); }
    await sleep(3000);
    rec.stop(); await sleep(500); log('sys', 'rec_stop');
    const blob = new Blob(chunks, { type: 'audio/webm' });
    await fetch('/upload?name=call.webm', { method: 'POST', body: blob });
    window.__done = true;
    await fetch('/upload?name=log.json', { method: 'POST', body: JSON.stringify(window.__log) });
  }
})();
