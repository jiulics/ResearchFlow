import { $ } from './dom.js'

document.body.insertAdjacentHTML(
  'beforeend',
  `<dialog id="film" aria-labelledby="film-title">
    <div class="topbar">
      <h2 id="film-title">产品演示</h2>
      <a class="video-link" href="./assets/demo.mp4" download="ResearchFlow-demo.mp4">下载 MP4</a>
      <button class="square" data-close aria-label="关闭视频">
        <svg class="icon" aria-hidden="true"><use href="./assets/icons.svg#close" /></svg>
      </button>
    </div>
    <video controls playsinline muted preload="none">
      <track label="English" kind="subtitles" srclang="en" src="./assets/demo.en.vtt" />
    </video>
  </dialog>`,
)

const film = $('#film')
const video = $('#film video')
const trigger = $('.release-links .video-link')

function openFilm() {
  if (film.open) return
  if (!video.src) video.src = trigger.href
  video.textTracks[0].mode = document.documentElement.lang === 'en' ? 'showing' : 'disabled'
  film.showModal()
  // Browsers with autoplay restrictions still expose the native play control.
  video.play().catch(() => video.focus())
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
