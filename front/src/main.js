import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'bootstrap/dist/css/bootstrap-utilities.min.css'
import './assets/theme/style.css'
import './assets/theme/account.css'
import './assets/theme/festival.css'
import './assets/theme/community.css'
import './assets/theme/assistant.css'
import './style.css'
import App from './App.vue'
import router from './router'
import { installAuth, useSession } from './stores/session'
import { notify, errorText } from './api'
import Icon from './components/Icon.vue'
import LoadState from './components/LoadState.vue'
import Pager from './components/Pager.vue'
import FestivalCard from './components/FestivalCard.vue'
import Photo from './components/Photo.vue'
const app = createApp(App)
app.use(createPinia())
installAuth(router)
app.use(router)
for (const [name, c] of Object.entries({ Icon, LoadState, Pager, FestivalCard, Photo }))
  app.component(name, c)
const session = useSession()
session.catalog()
if (session.key) session.refresh().catch((e) => notify(errorText(e)))
app.mount('#app')
