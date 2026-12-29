<template>
  <div class="site">
    <header class="top">
      <div class="nav">
        <a href="/" class="brand"><span class="logo"><Icon icon="hugeicons:mail-01" width="22" /></span> QuickMail</a>
        <div class="actions">
          <el-button text @click="setting.lang=setting.lang==='zh'?'en':'zh'">{{ setting.lang==='zh'?'EN':'中文' }}</el-button>
          <el-button plain @click="signOut" :loading="pending">{{ t('logOut') }}</el-button>
        </div>
      </div>
    </header>
    <QuickInbox standalone />
    <footer>{{ setting.lang==='zh'?'私人邮箱 · 与 Cloud Mail 同步，不会公开邮件内容':'Private mail · Synced with Cloud Mail, never public' }}</footer>
  </div>
</template>
<script setup>
import {ref} from 'vue'
import {Icon} from '@iconify/vue'
import {useI18n} from 'vue-i18n'
import {useRouter} from 'vue-router'
import {useSettingStore} from '@/store/setting'
import {useUserStore} from '@/store/user'
import {useEmailStore} from '@/store/email'
import {logout} from '@/request/login'
import QuickInbox from './index.vue'
const {t}=useI18n(), router=useRouter(), setting=useSettingStore()
const pending=ref(false)
async function signOut(){
  if(pending.value)return
  pending.value=true
  try {await logout()} finally {
    localStorage.removeItem('token')
    await router.replace('/login')
    useUserStore().$reset()
    useEmailStore().$reset()
    pending.value=false
  }
}
</script>
<style scoped>
.site {min-height:100%;background:#f0f5fc}
.top{background:#fff;border-bottom:1px solid #dae5f3}
.nav{max-width:1088px;padding:12px 24px;min-height:64px;margin:auto;display:flex;align-items:center;justify-content:space-between;gap:12px}
.brand{display:flex;align-items:center;gap:10px;font-size:20px;font-weight:750;color:#173b68;text-decoration:none}
.logo{width:36px;height:36px;background:#2465c6;color:#fff;display:grid;place-items:center;border-radius:12px}
.actions{display:flex;align-items:center;gap:8px}.actions :deep(.el-button){margin:0}
footer{text-align:center;padding:16px;color:#60728a;font-size:12px}
@media(max-width:600px){.nav{padding:12px}}
</style>
