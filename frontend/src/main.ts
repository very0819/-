import './styles/fonts.css'
import './styles/tokens.css'
import './styles/base.css'
import './styles/app.css'
import './styles/admin.css'
import './styles/inst.css'
import { startApp } from './router'

const root = document.getElementById('app')
if (root) startApp(root)
