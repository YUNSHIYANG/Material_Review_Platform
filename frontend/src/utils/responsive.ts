import { ref } from 'vue'

// 与 mobile.css 的断点一致，旋转屏幕时只切换布局。
const query = window.matchMedia('(max-width: 1000px)')
export const compact = ref(query.matches)
query.addEventListener('change', event => { compact.value = event.matches })
