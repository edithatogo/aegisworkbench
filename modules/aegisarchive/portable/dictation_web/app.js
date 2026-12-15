'use strict';
(() => {
  const get = id => document.getElementById(id);
  const token = location.hash.slice(1);
  history.replaceState(null, '', location.pathname);
  const state = {stage: 'empty', connected: false, wav: null, source: null, result: null,
    formatting: null, url: null, recorder: null, stream: null, timer: null, epoch: 0,
    maxBytes: 64 * 1024 * 1024, maxSeconds: 1800};
  const messages = {
    scope_or_token_refused: 'Session access was refused. Reopen the full local link printed by the launcher.',
    request_size: 'The selected audio or text exceeds the request limit.',
    audio_requires_16khz_mono_pcm16_wav: 'The prepared audio is not a valid 16 kHz mono PCM WAV.',
    audio_duration_limit: 'Select a recording between one sample and 30 minutes long.',
    truncated_audio: 'The audio file is incomplete. Open a complete recording.',
    audio_size_limit: 'The audio file exceeds the supported size limit.',
    audio_is_digital_silence: 'The recording contains only digital silence. Check the microphone or select another recording.',
    transcription_timed_out: 'Local transcription reached its time limit. Try a shorter recording or configure a longer timeout.',
    provider_reported_incomplete_transcript: 'The engine reported incomplete text. No partial transcript has been accepted.'
  };

  function status(message, error = false) {
    get('status').textContent = message;
    get('status').className = error ? 'error' : '';
  }

  function controls() {
    const empty = state.connected && state.stage === 'empty';
    get('audio-file').disabled = !empty;
    get('record').disabled = !empty || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder;
    get('stop').disabled = state.stage !== 'recording';
    get('clear').disabled = ['empty', 'transcribing'].includes(state.stage);
    get('format-commands').disabled = !state.connected || !['empty', 'ready'].includes(state.stage);
    get('transcribe').disabled = !state.connected || state.stage !== 'ready';
    get('save-audio').disabled = !state.wav || !['ready', 'review'].includes(state.stage);
    get('export-raw').disabled = state.stage !== 'review' || !state.result;
    const canExport = state.stage === 'review' && get('reviewed').checked && get('draft').value.trim().length > 0;
    get('export-text').disabled = !canExport;
    get('export-json').disabled = !canExport;
    get('review').setAttribute('aria-busy', String(state.stage === 'transcribing'));
  }

  async function api(path, body, audio = false) {
    const response = await fetch(path, {method: 'POST', credentials: 'omit', cache: 'no-store',
      headers: {'Authorization': 'Bearer ' + token, 'Content-Type': audio ? 'audio/wav' : 'application/json'},
      body: audio ? body : JSON.stringify(body)});
    const value = await response.json();
    if (!response.ok) throw new Error(messages[value.error] || 'The local request failed. Check the speech bundle and the selected recording.');
    return value;
  }

  function stopTracks() {
    if (state.stream) state.stream.getTracks().forEach(track => track.stop());
    state.stream = null;
    clearInterval(state.timer);
    state.timer = null;
  }

  function clearSession() {
    state.epoch += 1;
    if (state.recorder && state.recorder.state !== 'inactive') state.recorder.stop();
    state.recorder = null;
    stopTracks();
    get('audio').pause();
    get('audio').removeAttribute('src');
    get('audio').load();
    if (state.url) URL.revokeObjectURL(state.url);
    Object.assign(state, {stage: 'empty', wav: null, source: null, result: null, formatting: null, url: null});
    ['raw-text', 'draft', 'audio-file'].forEach(id => { get(id).value = ''; });
    ['segments', 'warnings', 'format-edits', 'recording-time', 'audio-description'].forEach(id => get(id).replaceChildren());
    ['audio', 'review', 'export', 'format-details'].forEach(id => { get(id).hidden = true; });
    get('reviewed').checked = false;
    get('format-commands').checked = false;
    controls();
    status('Session cleared. Choose a recording or start dictating.');
  }

  async function sha256(bytes) {
    const hash = await crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('');
  }

  function clock(seconds) {
    const minutes = Math.floor(seconds / 60);
    return minutes + ':' + (seconds % 60).toFixed(1).padStart(4, '0');
  }

  function sourceDuration(blob) {
    return new Promise((resolve, reject) => {
      const audio = new Audio();
      const url = URL.createObjectURL(blob);
      const finish = (error, duration) => {
        clearTimeout(timer); audio.onloadedmetadata = null; audio.onerror = null;
        audio.removeAttribute('src'); audio.load(); URL.revokeObjectURL(url);
        error ? reject(error) : resolve(duration);
      };
      const timer = setTimeout(() => finish(new Error('The browser could not read this recording. Export it as WAV and try again.')), 15000);
      audio.onloadedmetadata = () => finish(null, audio.duration);
      audio.onerror = () => finish(new Error('This browser cannot open the recording. Export it as WAV and try again.'));
      audio.preload = 'metadata'; audio.src = url;
    });
  }

  function wavBytes(samples) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const ascii = (offset, value) => { for (let i = 0; i < value.length; i += 1) view.setUint8(offset + i, value.charCodeAt(i)); };
    ascii(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true); ascii(8, 'WAVE'); ascii(12, 'fmt ');
    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    view.setUint32(24, 16000, true); view.setUint32(28, 32000, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
    ascii(36, 'data'); view.setUint32(40, samples.length * 2, true);
    samples.forEach((value, index) => {
      const bounded = Math.max(-1, Math.min(1, value));
      view.setInt16(44 + index * 2, Math.round(bounded < 0 ? bounded * 32768 : bounded * 32767), true);
    });
    return buffer;
  }

  async function prepare(blob, kind, epoch) {
    if (!blob.size || blob.size > state.maxBytes) throw new Error('Choose a non-empty recording no larger than 64 MiB.');
    if (kind === 'file') {
      const duration = await sourceDuration(blob);
      if (!Number.isFinite(duration) || duration <= 0 || duration > state.maxSeconds)
        throw new Error('Select a recording with a known duration of up to 30 minutes. Export it as WAV if its duration is unavailable.');
    }
    const bytes = await blob.arrayBuffer();
    const originalHash = await sha256(bytes);
    const decoded = await new OfflineAudioContext(1, 1, 16000).decodeAudioData(bytes);
    if (!decoded.length || decoded.duration > state.maxSeconds) throw new Error('The recording must be no longer than 30 minutes.');
    const rendering = new OfflineAudioContext(1, Math.ceil(decoded.duration * 16000), 16000);
    const source = rendering.createBufferSource(); source.buffer = decoded; source.connect(rendering.destination); source.start();
    const normalized = await rendering.startRendering();
    const wav = wavBytes(normalized.getChannelData(0));
    if (wav.byteLength > state.maxBytes) throw new Error('The prepared recording exceeds the audio size limit.');
    const normalizedHash = await sha256(wav);
    if (epoch !== state.epoch) return;
    state.wav = new Blob([wav], {type: 'audio/wav'});
    state.source = {kind, original_sha256: originalHash, original_bytes: blob.size,
      normalized_sha256: normalizedHash, conversion: 'browser_audio_decode_to_mono_pcm16_16000hz'};
    state.url = URL.createObjectURL(state.wav);
    get('audio').src = state.url; get('audio').hidden = false;
    get('audio-description').textContent = clock(decoded.duration) + ' · Ready for local transcription.';
    state.stage = 'ready'; controls(); status('Recording ready. Select Transcribe locally when you are ready.');
  }

  get('audio-file').addEventListener('change', async () => {
    const file = get('audio-file').files[0];
    if (!file || state.stage !== 'empty') return;
    const epoch = ++state.epoch; state.stage = 'preparing'; controls(); status('Preparing the recording in your browser…');
    try { await prepare(file, 'file', epoch); }
    catch (error) { if (epoch === state.epoch) { clearSession(); status(error.message || 'The browser could not prepare this recording.', true); } }
  });

  function stopRecording() {
    if (state.stage !== 'recording') return;
    state.stage = 'preparing'; controls(); status('Recording stopped. Preparing the audio…');
    state.recorder.stop(); stopTracks();
  }

  get('record').addEventListener('click', async () => {
    const epoch = ++state.epoch; state.stage = 'requesting'; controls(); status('Waiting for microphone permission…');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1,
        echoCancellation: false, noiseSuppression: false, autoGainControl: false}, video: false});
      if (epoch !== state.epoch || document.hidden) {
        stream.getTracks().forEach(track => track.stop());
        if (epoch === state.epoch) { clearSession(); status('Return to this page before starting a recording.'); }
        return;
      }
      state.stream = stream;
      const recorder = new MediaRecorder(stream); state.recorder = recorder;
      const chunks = []; let count = 0;
      recorder.ondataavailable = event => {
        if (epoch !== state.epoch) return;
        chunks.push(event.data); count += event.data.size;
        if (count > state.maxBytes) { clearSession(); status('Recording stopped at the memory limit. Use shorter recordings.', true); }
      };
      recorder.onerror = () => { if (epoch === state.epoch) { clearSession(); status('Recording failed. Check microphone access and try again.', true); } };
      recorder.onstop = async () => {
        if (epoch !== state.epoch) return;
        stopTracks(); state.recorder = null;
        try { await prepare(new Blob(chunks, {type: recorder.mimeType}), 'microphone', epoch); }
        catch (_) { if (epoch === state.epoch) { clearSession(); status('The browser could not prepare the recording. Try a supported browser or import a WAV.', true); } }
      };
      stream.getAudioTracks().forEach(track => track.addEventListener('ended', stopRecording));
      recorder.start(1000); state.stage = 'recording';
      const started = performance.now();
      get('recording-time').className = 'recording'; get('recording-time').textContent = '0:00.0';
      state.timer = setInterval(() => {
        const elapsed = (performance.now() - started) / 1000;
        get('recording-time').textContent = clock(elapsed);
        if (elapsed >= state.maxSeconds - 1) stopRecording();
      }, 250);
      controls(); status('Recording. Stop when you have finished dictating.');
    } catch (_) {
      if (epoch === state.epoch) { clearSession(); status('Microphone access was unavailable. You can open an existing recording instead.', true); }
    }
  });
  get('stop').addEventListener('click', stopRecording);
  get('clear').addEventListener('click', clearSession);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopRecording(); });
  window.addEventListener('pagehide', () => { state.epoch += 1; stopTracks(); });

  function renderTranscript() {
    const result = state.result;
    get('raw-text').value = result.raw_text; get('draft').value = state.formatting.text;
    get('reviewed').checked = false;
    const warningText = {
      confidence_not_available_from_provider_cli: 'The engine does not supply word confidence. Check the wording against the audio.',
      timestamps_not_available_for_all_text: 'Some text has no timestamps. Use the audio player to review it.',
      provider_timestamp_extends_beyond_audio: 'Some timing extends beyond the audio. Playback remains within the recording.',
      no_text_recognised: 'No words were recognised. Listen to the recording before continuing.'
    };
    get('warnings').replaceChildren();
    (result.warnings || []).forEach(code => {
      const item = document.createElement('li'); item.textContent = warningText[code] || 'Check this transcript carefully against the recording.';
      get('warnings').append(item);
    });
    get('format-edits').replaceChildren();
    state.formatting.edits.forEach(edit => {
      const item = document.createElement('li'); item.textContent = JSON.stringify(edit.spoken) + ' → ' + JSON.stringify(edit.replacement);
      get('format-edits').append(item);
    });
    get('format-details').hidden = state.formatting.edits.length === 0;
    get('segments').replaceChildren();
    const segments = result.segments || [];
    // ponytail: bounded DOM; the full original segment list remains in JSON export.
    segments.slice(0, 5000).forEach(segment => {
      const item = document.createElement('li');
      const timed = Number.isFinite(segment.start) && Number.isFinite(segment.end);
      if (timed) {
        const play = document.createElement('button'); play.type = 'button';
        play.textContent = clock(segment.start) + '–' + clock(segment.end) + ' · ' + segment.text;
        play.addEventListener('click', () => {
          get('audio').currentTime = Math.min(segment.start, get('audio').duration || segment.start);
          get('audio').play().catch(() => status('Use the audio player to start playback.', true));
        });
        item.append(play);
      } else item.textContent = 'No timestamp · ' + segment.text;
      get('segments').append(item);
    });
    get('timing-help').textContent = segments.length > 5000
      ? 'First 5,000 segments shown. The full timing list remains in JSON export.'
      : segments.length ? 'Select a segment to play from its timestamp. Timing is a model output.' : 'No timestamps are available. Review using the audio player.';
    get('review').hidden = false; get('export').hidden = false; get('review-heading').focus();
  }

  get('transcribe').addEventListener('click', async () => {
    state.stage = 'transcribing'; controls(); status('Transcribing locally. This may take several minutes…');
    try {
      const result = await api('/transcribe', state.wav, true);
      if (result.source?.sha256 !== state.source.normalized_sha256 || result.agentic !== false
          || typeof result.raw_text !== 'string' || typeof result.text !== 'string')
        throw new Error('The result could not be bound to the selected recording. No transcript was accepted.');
      let formatting = {text: result.text, edits: []};
      let formattingSkipped = false;
      if (get('format-commands').checked) {
        try { formatting = await api('/format', {text: result.text}); }
        catch (_) { formattingSkipped = true; get('format-commands').checked = false; }
      }
      state.result = result; state.formatting = formatting; state.stage = 'review'; renderTranscript(); controls();
      status(formattingSkipped
        ? 'Transcription ready. Spoken formatting could not be applied; the draft retains the original transcript. Review before exporting.'
        : 'Transcription ready. Review and edit the draft before exporting.');
    } catch (error) { state.stage = 'ready'; controls(); status(error.message || 'Local transcription failed.', true); }
  });
  get('draft').addEventListener('input', () => { get('reviewed').checked = false; controls(); });
  get('reviewed').addEventListener('change', controls);

  function download(blob, name) {
    const url = URL.createObjectURL(blob); const link = document.createElement('a');
    link.href = url; link.download = name; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  get('save-audio').addEventListener('click', () => {
    if (!state.wav || !['ready', 'review'].includes(state.stage)) return;
    download(state.wav, 'dictation-recording-' + state.source.normalized_sha256.slice(0, 12) + '.wav');
    status('Recording download requested. This is the prepared WAV used for transcription. Confirm it is saved before clearing the session.');
  });

  get('export-raw').addEventListener('click', () => {
    if (state.stage !== 'review' || !state.result) return;
    const value = {schema_version: 1, transcription: state.result, browser_audio: state.source,
      document: {text: state.result.raw_text, reviewed: false, formatting_edits: []}};
    download(new Blob([JSON.stringify(value, null, 2) + '\n'], {type: 'application/json;charset=utf-8'}),
      'dictation-raw-' + state.source.normalized_sha256.slice(0, 12) + '.json');
    status('Raw result download requested. It remains unreviewed and contains no draft edits. Confirm it is saved before clearing the session.');
  });

  function exportDocument(json) {
    if (state.stage !== 'review' || !get('reviewed').checked || !get('draft').value.trim()) return;
    const text = get('draft').value;
    const value = {schema_version: 1, transcription: state.result, browser_audio: state.source,
      document: {text, reviewed: true, review_basis: 'operator_confirmation', reviewed_at: new Date().toISOString(),
        formatting_edits: state.formatting.edits, manually_edited: text !== state.formatting.text}};
    const blob = new Blob([json ? JSON.stringify(value, null, 2) + '\n' : text + '\n'],
      {type: json ? 'application/json;charset=utf-8' : 'text/plain;charset=utf-8'});
    download(blob, json ? 'dictation.json' : 'dictation.txt');
    status('Export requested. Keep this page open until the file has been saved, then clear the session.');
  }
  get('export-text').addEventListener('click', () => exportDocument(false));
  get('export-json').addEventListener('click', () => exportDocument(true));
  window.addEventListener('beforeunload', event => {
    if (state.wav || ['recording', 'requesting', 'preparing', 'transcribing'].includes(state.stage)) {
      event.preventDefault(); event.returnValue = '';
    }
  });

  async function connect() {
    if (!/^[A-Za-z0-9_-]{43}$/.test(token)) { status('Open the full local link printed by the launcher to start a session.', true); return; }
    try {
      const capabilities = await api('/status', {});
      if (capabilities.agentic !== false) throw new Error('The selected service is not a dictation service.');
      state.maxBytes = capabilities.max_audio_bytes; state.maxSeconds = capabilities.max_audio_seconds;
      state.connected = true; controls(); status('Ready. Choose a recording or start dictating.');
    } catch (error) { status(error.message || 'The local transcription service is unavailable.', true); }
  }
  connect();
})();
