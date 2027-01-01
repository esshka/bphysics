// The video is a capture of the native app. Readouts hold the last measured
// sample until the next half-second tick, including during a seek.
function initPlayer(runs) {
  const get = id => document.getElementById(id)
  const video = document.querySelector('video')
  const transport = document.querySelector('.transport')
  const toggle = get('toggle')
  const seek = get('seek')
  const end = Number(seek.max)
  const notes = {
    coupled: 'The pump returns water to the upper tank. The flow keeps the wheel turning under load.',
    finite: 'The upper tank drains. Water builds up below the wheel and briefly turns it backwards.',
    'one-way': 'Water hits the blades, but the wheel receives no impulse. It stays still even at full flow.'
  }
  let mode = 'coupled'
  let position = Number(seek.value)
  const x = i => 4 + i * 264 / (runs[mode].length - 1)
  const y = rpm => 71 - rpm * 2.56

  function show(seconds) {
    position = Math.min(seconds, end)
    const index = Math.floor(position * 2)
    const [rpm, power] = runs[mode][index]
    get('rpm').textContent = rpm.toFixed(1)
    get('power').textContent = power.toFixed(1)
    get('cursor').setAttribute('d', 'M' + x(index) + ' 3V78')
    get('sample').setAttribute('cx', x(index))
    get('sample').setAttribute('cy', y(rpm))
    seek.value = position
    get('time').textContent = position.toFixed(1) + ' / ' + end.toFixed(1) + ' s'
  }

  function plot() {
    get('explain').textContent = notes[mode]
    const path = runs[mode].map(([rpm], i) => x(i) + ' ' + y(rpm)).join(' L')
    get('trace').setAttribute('d', 'M' + path)
    show(position)
  }

  function playbackState() {
    toggle.setAttribute('aria-label', video.paused ? 'Play recording' : 'Pause recording')
    toggle.querySelector('path').setAttribute('d',
      video.paused ? 'M5 3v18l16-9Z' : 'M5 4h5v16H5ZM14 4h5v16h-5Z')
  }

  function jump(seconds) {
    show(seconds)
    if (video.readyState >= 1) video.currentTime = position
  }

  function play() {
    if (position >= end) jump(0)
    video.play().catch(playbackState)
  }

  function togglePlayback() {
    if (video.paused) play()
    else video.pause()
  }

  function controls(enabled) {
    video.controls = !enabled
    transport.hidden = !enabled
    get('interactive').hidden = !enabled
    get('fallback').hidden = enabled
  }

  function restorePosition() {
    video.currentTime = position
  }

  if (!runs || video.error) return
  document.querySelector('fieldset').addEventListener('change', event => {
    const playing = !video.paused
    mode = event.target.value
    plot()
    for (const source of video.querySelectorAll('source')) {
      source.src = mode + '.' + source.type.split('/')[1]
    }
    video.load()
    if (playing) play()
  })
  toggle.addEventListener('click', togglePlayback)
  video.addEventListener('click', () => { if (!video.controls) togglePlayback() })
  get('replay').addEventListener('click', () => { jump(0); play() })
  seek.addEventListener('input', () => jump(Number(seek.value)))
  video.addEventListener('loadedmetadata', restorePosition)
  video.addEventListener('play', playbackState)
  video.addEventListener('pause', playbackState)
  video.addEventListener('timeupdate', () => {
    if (video.readyState >= 1) show(video.currentTime)
  })
  video.addEventListener('error', () => controls(false))
  document.querySelector('input[value="coupled"]').checked = true
  plot()
  controls(true)
  if (video.readyState >= 1) restorePosition()
}

initPlayer(window.sluiceRuns)
