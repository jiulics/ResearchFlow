import { $ } from './dom.js'

document.body.insertAdjacentHTML(
  'beforeend',
  `<dialog id="film" aria-labelledby="film-title">
    <div class="topbar">
      <h2 id="film-title">产品演示</h2>
      <a class="video-link" href="./assets/demo.mp4?audio=2" download="ResearchFlow-demo.mp4">下载 MP4</a>
      <button class="square" data-close aria-label="关闭视频">
        <svg class="icon" aria-hidden="true"><use href="./assets/icons.svg#close" /></svg>
      </button>
    </div>
    <div class="film-stage">
      <video controls playsinline preload="none" aria-labelledby="film-title">
        <track label="English" kind="subtitles" srclang="en" src="./assets/demo.en.vtt?v=3" />
        <track label="中文" kind="captions" srclang="zh-CN" src="./assets/demo.zh.vtt?v=3" />
      </video>
      <button class="button primary film-play" hidden>点击播放中文讲解</button>
    </div>
  </dialog>`,
)

const film = $('#film')
const video = $('#film video')
const trigger = $('.release-links .video-link')

const play = $('#film .film-play')

async function startNarration() {
  play.hidden = true
  try {
    await video.play()
  } catch (error) {
    if (!film.open || error.name === 'AbortError') return
    if (error.name === 'NotAllowedError') {
      play.hidden = false
      play.focus()
    } else {
      $('#film a').focus()
    }
  }
}

play.addEventListener('click', startNarration)
video.addEventListener('playing', () => {
  play.hidden = true
})

function openFilm() {
  if (film.open) return
  if (!video.src) {
    video.poster = './assets/demo-cover.png'
    video.src = trigger.href
  }
  video.textTracks[0].mode = document.documentElement.lang === 'en' ? 'showing' : 'disabled'
  film.showModal()
  startNarration()
}

trigger.addEventListener('click', (event) => {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  openFilm()
})

film.addEventListener('close', () => {
  video.pause()
  if (location.hash === '#demo') history.replaceState(null, '', location.pathname + location.search)
})

function followDemoLink() {
  if (location.hash === '#demo') openFilm()
}

window.addEventListener('DOMContentLoaded', followDemoLink)
window.addEventListener('hashchange', followDemoLink)
