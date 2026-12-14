import { watch, type Ref } from 'vue'
import { useRoute } from 'vue-router'
import { json, errorText } from '../../api/http'
import type { Mark } from '../reader/pdf'
import type { PageLink } from './records'

type Origin = PageLink & { rects: number[][] }

// A copied note points to the first PDF, even if the original annotation was later edited.
export function useReaderLink(
  paper: number,
  version: Ref<number>,
  marks: Ref<Mark[]>,
  jump: (page: number, mark?: Mark) => void,
  status: Ref<string>,
) {
  const route = useRoute()
  async function reveal() {
    const { page, annotation, origin } = route.query
    if (origin) {
      try {
        const snapshot = await json<Origin>('/annotations/' + Number(origin) + '/origin')
        if (snapshot.paper_id !== paper || snapshot.version_id !== version.value) {
          throw new Error('出处所在的文献已变更，请从批注总览重新打开。')
        }
        const mark = {
          id: -Number(origin),
          page: snapshot.page,
          rects: snapshot.rects,
          color: '#bcd6ff',
          text: '',
          quote: '',
          kind: 'highlight',
        }
        jump(snapshot.page, mark)
        status.value = '已返回原始出处 · PDF #' + version.value + ' 第 ' + snapshot.page + ' 页'
      } catch (e) {
        status.value = errorText(e)
      }
      return
    }
    if (annotation) {
      const mark = marks.value.find((item) => item.id === Number(annotation))
      if (mark) return jump(mark.page, mark)
      status.value = '此版本中未找到这条批注，请从批注总览重新打开。'
    }
    if (page) jump(Number(page))
  }
  watch(() => [route.query.page, route.query.annotation, route.query.origin], reveal)
  return reveal
}
