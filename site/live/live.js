// Starts the sluice built from apps/sluice-web. bgpu.js lends it WebGPU,
// web.js a canvas with its input, and the three functions below time and text.
import { Host } from './bgpu.js'
import { windows } from './web.js'

const get = id => document.getElementById(id)
const card = get('card'), start = get('start'), status = get('status'), stage = get('stage'), touch = get('touch')
const query = new URLSearchParams(location.search)
const supported = navigator.gpu && 'Suspending' in WebAssembly
// The panel in the canvas needs the room of a desktop window.
const small = () => stage.clientWidth < 900 || stage.clientHeight < 480
let module, canvas

// Firefox looks for finished GPU work every 100 ms, or whenever something is
// submitted. The next tick needs the forces on the wheel much earlier.
const firefox = navigator.userAgent.includes('Firefox')
const nudged = (host, f) => async (...a) => {
  const timer = setInterval(() => host.things.find(x => x instanceof GPUDevice)?.queue.submit([]), 1)
  try { return await f(...a) } finally { clearInterval(timer) }
}

function tell(text, failed = false) {
  status.textContent = text
  status.classList.toggle('failed', failed)
}

function press(key) {
  canvas?.dispatchEvent(new KeyboardEvent('keydown', { key }))
  canvas?.focus()
}

// The program runs until Escape or an error and gives its exit code.
// With ticks it prints the trace of --diagnose to the console instead.
async function play(particles, ticks = 0) {
  const host = new Host(), sleeps = f => new WebAssembly.Suspending(f)
  let failure = ''
  const env = {
    ...host.imports(f => sleeps(firefox ? nudged(host, f) : f)), ...windows(host, stage),
    sluice_page_time: () => performance.now(),
    sluice_page_rest: sleeps(ms => new Promise(r => setTimeout(r, ms))),
    sluice_page_say: (at, length, isError) => {
      const text = host.text(at, length).trimEnd()
      if (isError) failure = text
      console[isError ? 'error' : 'log'](text)
    },
  }
  const size = new ResizeObserver(() => {
    const scale = Math.min(devicePixelRatio, 2)
    env.bgpu_window_resize(+canvas.dataset.rawHandle, Math.round(canvas.clientWidth * scale), Math.round(canvas.clientHeight * scale))
  })
  const open = env.bgpu_window_open
  env.bgpu_window_open = (...a) => {
    const id = open(...a)
    canvas = stage.lastElementChild
    size.observe(canvas)
    if (small()) press('h')
    return id
  }
  // The first frame is ready once the program asks for the second.
  const next = () => new Promise(r => requestAnimationFrame(() => r()))
  env.bgpu_web_next_frame = sleeps(() => {
    if (!card.hidden) {
      document.body.classList.add('running')
      card.hidden = true
      touch.hidden = !small()
      canvas.focus()
    }
    return next()
  })

  try {
    if (!await navigator.gpu.requestAdapter()) throw Error('WebGPU found no graphics card here. Check that hardware acceleration is on in the browser settings.')
    module ??= await WebAssembly.compileStreaming(fetch('sluice.wasm'))
    const { exports } = await WebAssembly.instantiate(module, { env })
    host.program = exports
    tell('Preparing the GPU…')
    await next()
    const code = await WebAssembly.promising(exports.sluice_run)(particles, 1280, 720, ticks)
    if (code) throw Error(failure || `The demo stopped with code ${code}.`)
  } finally {
    size.disconnect()
    canvas?.remove()
    canvas = undefined
  }
}

card.addEventListener('submit', async event => {
  event.preventDefault()
  start.disabled = true
  tell('Loading…')
  try {
    await play(+new FormData(card).get('particles'), +(query.get('trace') ?? 0))
    tell('Stopped. Start again with any number of particles.')
  } catch (error) {
    console.error(error)
    tell(error.message, true)
  }
  document.body.classList.remove('running')
  card.hidden = false
  touch.hidden = true
  start.disabled = false
  start.focus()
})

touch.addEventListener('click', event => {
  const { key } = event.target.dataset
  if (key) press(key)
})

const wanted = query.get('particles') ?? (matchMedia('(pointer: coarse)').matches ? '100000' : '250000')
const choice = card.querySelector(`input[value="${CSS.escape(wanted)}"]`)
if (choice) choice.checked = true
if (!supported) {
  start.disabled = true
  tell('This browser cannot run the demo. It needs WebGPU and WebAssembly promise integration: Chrome or Edge 137, Firefox 153, Safari 27 or newer. The recordings on the main page work everywhere.', true)
}
