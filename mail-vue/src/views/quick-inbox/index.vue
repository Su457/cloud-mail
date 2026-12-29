<template>
  <div :class="['quick-page', {standalone}]">
    <div class="quick-shell">
      <div class="intro">
        <div>
          <p class="eyebrow"><Icon icon="hugeicons:mailbox-01" width="18" /> {{ standalone ? "QUICKMAIL" : "CLOUD MAIL" }}</p>
          <h1>{{ standalone ? (setting.lang === 'zh' ? '我的快捷邮箱' : 'Your quick mailbox') : t('quickInbox') }}</h1>
          <p>{{ t('quickDescription') }}</p>
        </div>
        <span class="private"><Icon icon="hugeicons:lock-key" width="17" /> {{ t('quickPrivate') }}</span>
      </div>
      <section v-if="hasPerm('account:query')" class="card setup">
        <form v-if="canCreate" @submit.prevent="createMailbox">
          <div class="form-grid">
            <label>{{ t('quickPrefix') }}
              <div class="prefix-row">
                <el-input v-model="prefix" :placeholder="t('emailAccount')" autocomplete="off" maxlength="64" :disabled="creating" />
                <el-button native-type="button" :disabled="creating" @click="randomName" :title="t('quickRandom')"><Icon icon="hugeicons:shuffle" width="19" /> <span>{{ t('quickRandom') }}</span></el-button>
              </div>
            </label>
            <label>{{ t('quickDomain') }}
              <el-select v-model="domain" :disabled="creating" :placeholder="t('select')">
                <el-option v-for="d in setting.domainList" :key="d" :label="d" :value="d" />
              </el-select>
            </label>
            <label>{{ t('quickGroup') }}
              <div class="prefix-row">
                <el-select v-model="groupId" :disabled="!groupsReady || creating" :placeholder="t('groupDestination')">
                  <el-option :value="0" :label="t('groupUnsorted')" />
                  <el-option v-for="g in groups" :key="g.id" :value="g.id" :label="g.name" />
                </el-select>
                <el-button native-type="button" :disabled="!groupsReady || creating" @click="newGroup">{{ t('groupCreate') }}</el-button>
              </div>
            </label>
          </div>
          <div class="form-footer">
            <span>{{ groupsReady ? t('quickGroupHint') : t('quickGroupUnavailable') }}</span>
            <el-button v-if="!groupsReady" native-type="button" @click="loadGroups">{{ t('quickRefresh') }}</el-button>
            <el-button type="primary" native-type="submit" :loading="creating" :disabled="!groupsReady || accountsBusy || !domain || !prefix.trim()">{{ t('quickCreate') }}</el-button>
          </div>
          <div v-if="showVerify" ref="verifyEl" class="verify"></div>
        </form>
        <p v-else>{{ t('quickCreateDisabled') }}</p>
        <div class="mine">
          <label>{{ t('quickMine') }} ({{ accounts.length }})
            <el-select v-model="selectedId" filterable :loading="accountsBusy" :placeholder="t('quickChoose')" @change="selectMailbox" :disabled="creating || accountsBusy">
              <el-option v-for="a in accounts" :key="a.accountId" :label="a.email + (membership.get(a.accountId) ? ' · '+groupName(membership.get(a.accountId)) : '')" :value="a.accountId"/>
            </el-select>
          </label>
          <el-button :loading="accountsBusy" :disabled="creating" @click="refreshAccounts">{{ t('quickRefreshAccounts') }}</el-button>
        </div>
        <div class="address" v-if="selected">
          <div><p>{{ t('quickCurrent') }} · {{ t('quickSelectGroup',{name: groupName(membership.get(selectedId))}) }}</p><strong>{{ selected.email }}</strong></div>
          <el-button type="primary" @click="copy(selected.email)" :title="t('quickAddress')"><Icon icon="hugeicons:copy-01" width="18" /> {{ t('copy') }}</el-button>
        </div>
      </section>
      <section class="card inbox">
        <header class="inbox-header">
          <div><h2>{{ t('inbox') }} <span v-if="selected">{{ total }}</span></h2>
            <p class="status"><span :class="['status-dot',{off:!live}]"></span>{{ live ? t('quickAuto') : t('quickOff') }}</p></div>
          <el-switch v-if="standalone" v-model="localLive" :active-text="setting.lang === 'zh' ? '自动刷新' : 'Live refresh'" />
          <el-button :disabled="!selected" :loading="mailBusy" @click="loadMail(false)"><Icon icon="hugeicons:refresh" width="18" /> {{ t('quickRefresh') }}</el-button>
        </header>
        <div v-if="!selected" class="empty-state">{{ t('quickNoSelection') }}</div>
        <div v-else-if="mailError" class="empty-state" role="alert">{{ t('quickError') }}</div>
        <div v-else-if="mailBusy && !messages.length" class="empty-state">{{ t('quickLoading') }}</div>
        <div v-else-if="!messages.length" class="empty-state"><Icon icon="hugeicons:mailbox-01" width="36" /><p>{{ t('quickEmpty') }}</p></div>
        <div v-else class="message-list">
          <article v-for="m in messages" :key="m.emailId" class="message">
            <div class="sender-avatar">{{ (m.name || m.sendEmail || '?').slice(0,1).toUpperCase() }}</div>
            <div class="message-main">
              <div class="sender"><strong>{{ m.name || m.sendEmail }}</strong><span>{{ m.createTime ? fromNow(m.createTime) : '' }}</span></div>
              <button type="button" class="subject" @click="openMessage(m)">{{ m.subject || t('message') }}</button>
              <p>{{ m.listText }}</p>
            </div>
            <div class="message-actions">
              <el-button v-if="m.code" type="success" plain @click="copy(m.code)" :title="t('quickCodeCopy')"><Icon icon="hugeicons:copy-01" width="16" /> {{ m.code }}</el-button>
              <el-button text @click="openMessage(m)" :loading="openingId === m.emailId">{{ t('quickOpen') }}</el-button>
            </div>
          </article>
          <el-button v-if="messages.length < total" class="more" text :loading="mailBusy" @click="loadMail(true)">{{ t('quickLoadMore') }}</el-button>
        </div>
      </section>
    </div>
    <el-dialog v-if="standalone" v-model="showDetail" :title="detail?.subject || t('message')" width="min(680px, 94vw)" destroy-on-close>
      <div v-if="detail" class="detail">
        <p>{{ detail.name || detail.sendEmail }} · {{ detail.sendEmail }}</p>
        <p>{{ detail.createTime }}</p>
        <el-button v-if="detail.code" type="success" plain @click="copy(detail.code)">{{ detail.code }} · {{ t('copy') }}</el-button>
        <ShadowHtml v-if="detail.content" :html="detail.content.replace(/{{domain}}/g, toOssDomain(setting.settings.r2Domain) + '/')" />
        <pre v-else>{{ detail.text || detail.listText }}</pre>
        <p v-for="att in detail.attList || []" :key="att.attId"><a :href="cvtR2Url(att.key)" target="_blank" rel="noopener noreferrer">{{ att.filename }}</a></p>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { Icon } from '@iconify/vue'
import ShadowHtml from '@/components/shadow-html/index.vue'
import { cvtR2Url, toOssDomain } from '@/utils/convert.js'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import http from '@/axios'
import { accountAdd, accountList } from '@/request/account'
import { emailList } from '@/request/email'
import { useSettingStore } from '@/store/setting'
import { useUserStore } from '@/store/user'
import { useAccountStore } from '@/store/account'
import { useEmailStore } from '@/store/email'
import { hasPerm } from '@/perm/perm'
import { isEmail } from '@/utils/verify-utils'
import { fromNow } from '@/utils/day'
import { reloadTurnstileScript } from '@/utils/turnstile-script'
import { createWsClient, isAutoRefreshEnabled } from '@/websocket/client'
const { standalone } = defineProps({standalone: {type: Boolean, default: false}})
const { t } = useI18n()
const router = useRouter()
const setting = useSettingStore()
const user = useUserStore()
const accountStore = useAccountStore()
const emailStore = useEmailStore()
const key = 'cloud-mail:quick-inbox:' + user.user.userId
let saved = {}
try { saved = JSON.parse(localStorage.getItem(key) || '{}') || {} } catch {}
const prefix = ref('')
const domain = ref(setting.domainList.includes(saved.domain) ? saved.domain : setting.domainList[0])
const groups = ref([])
const membership = ref(new Map())
const groupsReady = ref(false)
const groupId = ref(Number(saved.groupId) || 0)
const accounts = ref([])
const accountsBusy = ref(false)
const selectedId = ref(0)
const selected = computed(() => accounts.value.find(a => a.accountId === selectedId.value))
const creating = ref(false)
const canCreate = computed(() => hasPerm('account:query') && hasPerm('account:add') &&
  Number(setting.settings.addEmail) === 0 && Number(setting.settings.manyEmail) === 0)
const localLive = ref(saved.live ?? false)
const live = computed(() => standalone ? localLive.value : isAutoRefreshEnabled(setting.settings.autoRefresh))
const showDetail = ref(false)
const detail = ref(null)
const messages = ref([])
const total = ref(0)
const mailBusy = ref(false)
const mailError = ref(false)
const openingId = ref(0)
const showVerify = ref(false)
const verifyEl = ref(null)
let widget = null, token = '', disposed = false, requestNo = 0, refreshTimer = null, pendingRefresh = false
const ws = createWsClient('inbox')
function remember() {
  try { localStorage.setItem(key, JSON.stringify({domain: domain.value, groupId: groupId.value, selectedId: selectedId.value, live: localLive.value})) } catch {}
}
function groupName(id) { return groups.value.find(g => g.id === id)?.name || t('groupUnsorted') }
function applyGroups(data) {
  groups.value = data.groups
  membership.value = new Map(data.membership.map(m => [m.accountId,m.groupId]))
  groupsReady.value = true
  if (!groups.value.some(g => g.id === groupId.value)) groupId.value = 0
}
async function loadGroups() {
  try { applyGroups(await http.get('/account/groups')) } catch { groupsReady.value = false }
}
async function newGroup() {
  let value
  try {
    value = (await ElMessageBox.prompt(t('groupName'),t('groupCreate'),{
      inputValidator: v => !!v?.trim() && [...v.trim()].length <= 48,
      inputErrorMessage:t('groupNameLimit'),confirmButtonText:t('save'),cancelButtonText:t('cancel')
    })).value.trim()
  } catch { return }
  try {
    const data = await http.put('/account/groups',{action:'create',name:value})
    applyGroups(data)
    groupId.value = groups.value.find(g=>g.name === value)?.id || 0
    remember()
    accountStore.mailboxChange++
  } catch {}
}
async function loadAccounts() {
  if (disposed || accountsBusy.value || creating.value) return
  accountsBusy.value = true
  try {
    // The API returns at most 30 rows, sorted by sort DESC then accountId ASC.
    // Use the server cursor, not the rendered array (which can be re-ordered).
    const all = new Map()
    let cursor = null
    while (!disposed) {
      const batch = await accountList(cursor?.accountId || 0, 30, cursor?.sort ?? null)
      if (!Array.isArray(batch)) throw Error('Invalid mailbox list')
      for (const account of batch) all.set(account.accountId, account)
      if (batch.length < 30) break
      const next = batch.at(-1)
      if (cursor && next.accountId === cursor.accountId && next.sort === cursor.sort) {
        throw Error('Mailbox pagination did not advance')
      }
      cursor = next
    }
    if (disposed) return
    const previous = selectedId.value
    accounts.value = [...all.values()]
    const wanted = previous || saved.selectedId || accountStore.currentAccountId
    selectedId.value = all.has(wanted) ? wanted
      : accounts.value.find(a => a.accountId === accountStore.currentAccountId)?.accountId || accounts.value[0]?.accountId || 0
    if (previous !== selectedId.value || !previous) selectMailbox()
  } catch {
    // Do not replace an already loaded list with a partial list on a network error.
    if (!disposed) ElMessage.error(t('quickAccountsLoadFailed'))
  } finally {
    accountsBusy.value = false
  }
}
async function refreshAccounts() {
  if (disposed || accountsBusy.value || creating.value) return
  await Promise.all([loadAccounts(), loadGroups()])
}
function randomName() {
  const hex = Array.from(crypto.getRandomValues(new Uint8Array(8)),b=>b.toString(16).padStart(2,'0')).join('')
  prefix.value = ('mail'+hex).padEnd(Math.min(64,Number(setting.settings.minEmailPrefix)||4),'x')
}
async function verify() {
  showVerify.value = true
  await nextTick()
  if (widget !== null) return
  try {
    const api = window.turnstile?.render ? window.turnstile : await reloadTurnstileScript()
    if (disposed || !verifyEl.value) return
    widget = api.render(verifyEl.value,{sitekey:setting.settings.siteKey,callback: v => {token=v},'expired-callback':()=>{token=''},'error-callback':()=>{token=''}})
  } catch { ElMessage.error(t('verifyModuleFailed',{action:t('add')})) }
}
function clearVerify() {
  if (widget !== null) { try { window.turnstile?.remove(widget) } catch {} }
  widget = null; token = ''; showVerify.value = false
}
async function createMailbox() {
  if (!canCreate.value || creating.value || !groupsReady.value) return
  const name = prefix.value.trim()
  const address = name + domain.value
  if (name.length < Number(setting.settings.minEmailPrefix)) { ElMessage.error(t('minEmailPrefix',{msg:setting.settings.minEmailPrefix})); return }
  if (!setting.domainList.includes(domain.value) || !isEmail(address)) { ElMessage.error(t('notEmailMsg')); return }
  const needsVerify = Number(setting.settings.addEmailVerify)===0 ||
    (Number(setting.settings.addEmailVerify)===2 && setting.settings.addVerifyOpen)
  if (needsVerify && !token) { await verify(); return }
  creating.value = true
  try {
    const a = await accountAdd(address,token,groupId.value || null)
    setting.settings.addVerifyOpen = a.addVerifyOpen
    clearVerify()
    prefix.value = ''
    accounts.value.unshift(a)
    if (groupId.value) membership.value.set(a.accountId,groupId.value)
    selectedId.value = a.accountId
    accountStore.mailboxChange++
    user.refreshUserInfo()
    selectMailbox()
    ElMessage.success(t('quickCreated'))
    await loadGroups()
  } catch (err) {
    clearVerify()
    if (err?.code === 400 && needsVerify) await verify()
    await loadGroups()
  } finally { creating.value = false }
}
function selectMailbox() {
  requestNo++
  mailBusy.value = false
  messages.value=[]; total.value=0; mailError.value=false
  remember()
  loadMail(false)
}
async function loadMail(append=false) {
  if (!selected.value || disposed) return
  if (mailBusy.value) { if (!append) pendingRefresh=true; return }
  const seq=++requestNo, id=selectedId.value, cursor=append ? messages.value.at(-1)?.emailId : 0
  mailBusy.value=true; mailError.value=false
  try {
    // Explicitly query only the selected mailbox, never "all receive".
    const data=await emailList(id,0,cursor,0,30,0,0)
    if (disposed || seq!==requestNo || selectedId.value!==id) return
    if (append) {
      const ids=new Set(messages.value.map(m=>m.emailId))
      messages.value.push(...data.list.filter(m=>!ids.has(m.emailId)))
    } else messages.value=data.list
    total.value=data.total
  } catch { if (seq===requestNo) mailError.value=true }
  finally { if (seq===requestNo) { mailBusy.value=false; if (pendingRefresh) {pendingRefresh=false; void loadMail(false)} } }
}
function scheduleRefresh() {
  clearTimeout(refreshTimer)
  refreshTimer=setTimeout(()=>loadMail(false),200)
}
async function copy(value) {
  try { await navigator.clipboard.writeText(value); ElMessage.success(t('copySuccessMsg')) }
  catch { ElMessage.error(t('copyFailMsg')) }
}
async function openMessage(m) {
  if (openingId.value || !selected.value) return
  const id=selectedId.value; openingId.value=m.emailId
  try {
    const data=await emailList(id,0,m.emailId+1,0,1,0,1)
    const found=data.list.find(e=>e.emailId===m.emailId)
    if (!found || id!==selectedId.value || disposed) throw Error('missing')
    emailStore.applyFullList([found])
    if (standalone) {detail.value=emailStore.toContentEmail(found); showDetail.value=true; return}
    emailStore.contentData={ email:emailStore.toContentEmail(found),delType:'logic',showStar:true,showReply:true,showUnread:true }
    router.push({name:'content',params:{mailbox:'inbox'}})
  } catch { ElMessage.error(t('quickReadFail')) }
  finally {openingId.value=0}
}
watch([domain,groupId],remember)
watch(live,()=>ws.sync())
watch(localLive,remember)
watch(showDetail, visible => {if (!visible) detail.value=null})
onMounted(async ()=>{
  if (!hasPerm('account:query')) return
  await Promise.all([loadGroups(),loadAccounts()])
  if (disposed) return
  ws.start({isEnabled:()=>live.value,onMessage:event=>{
    if (Number(event.accountId)===selectedId.value || event.accountId == null) scheduleRefresh()
  },onConnect:scheduleRefresh,onReconnect:scheduleRefresh})
  document.addEventListener('visibilitychange',onVisibility)
})
function onVisibility() {
  if (document.visibilityState !== 'visible') return
  void refreshAccounts()
  if (live.value) scheduleRefresh()
}
onBeforeUnmount(()=>{
  disposed=true; requestNo++
  clearTimeout(refreshTimer); clearVerify(); ws.stop()
  detail.value=null
  document.removeEventListener('visibilitychange',onVisibility)
})
</script>

<style scoped>
.standalone.quick-page { background: linear-gradient(160deg,#e4efff 0%,#f5f8ff 45%,#f0f5fc 100%); height:auto; min-height:calc(100vh - 64px); }
.standalone .card { box-shadow: 0 14px 40px #265baa13; border-color:#dbe6f6; }
.standalone .eyebrow { color:#2465c6; }
.standalone .intro { padding:12px 0 8px; }
.detail {display:grid;gap:12px;min-width:0;overflow-wrap:anywhere}.detail pre{white-space:pre-wrap;font:inherit}.detail :deep(.content-box){max-height:55vh;overflow:auto;}
.quick-page { min-width:0; height:100%; overflow:auto; background:var(--el-bg-color-page); padding:32px 24px 48px; box-sizing:border-box; }
.quick-shell { width:min(1040px,100%); margin:0 auto; display:grid; gap:20px; }
.intro { display:flex; align-items:flex-end; justify-content:space-between; gap:18px; }
.eyebrow { display:flex; align-items:center; gap:7px; color:var(--el-color-primary); font-size:12px; font-weight:700; letter-spacing:.14em; }
h1 { font-size:32px; font-weight:700; margin:8px 0; letter-spacing:-.03em; color:var(--el-text-color-primary); }
p { margin:0; color:var(--el-text-color-secondary); line-height:1.55; }
.private { color:var(--el-text-color-secondary); font-size:12px; display:flex; align-items:center; gap:6px; max-width:280px; line-height:1.5; }
.card { background:var(--el-bg-color); border:1px solid var(--el-border-color-lighter); border-radius:16px; padding:22px; box-shadow:0 6px 24px #14213d08; min-width:0; }
.form-grid { display:grid; grid-template-columns:1.25fr .8fr 1.15fr; gap:14px; }
label { display:grid; gap:8px; font-size:13px; font-weight:600; color:var(--el-text-color-regular); min-width:0; }
.prefix-row { display:flex; gap:8px; min-width:0; }
.prefix-row :deep(.el-input), .prefix-row :deep(.el-select) { min-width:0; flex:1; }
.prefix-row :deep(.el-button span) { gap:4px; }
.form-footer { display:flex; align-items:center; justify-content:flex-end; gap:12px; margin-top:18px; }
.form-footer > span { margin-right:auto; font-size:12px; color:var(--el-text-color-secondary); }
.verify { margin-top:12px; }
.mine { border-top:1px solid var(--el-border-color-lighter); padding-top:18px; margin-top:18px; display:flex; gap:10px; align-items:flex-end; }
.mine label { flex:1; }
.address { margin-top:20px; padding:18px; background:var(--el-color-primary-light-9); border:1px solid var(--el-color-primary-light-7); border-radius:12px; display:flex; align-items:center; justify-content:space-between; gap:14px; }
.address p { font-size:12px; margin-bottom:5px; }
.address strong { font-size:clamp(16px,2.4vw,25px); overflow-wrap:anywhere; color:var(--el-text-color-primary); }
.inbox-header { display:flex; align-items:center; justify-content:space-between; gap:10px; padding-bottom:14px; border-bottom:1px solid var(--el-border-color-lighter); }
h2 { margin:0 0 5px; font-size:20px; color:var(--el-text-color-primary); }
h2 span { color:var(--el-color-primary); font-size:13px; font-weight:600; margin-left:5px; }
.status { font-size:12px; display:flex; align-items:center; gap:6px; }.status-dot { width:8px; height:8px; background:#21b583; border-radius:50%; }.status-dot.off { background:#9da4ad; }
.empty-state { padding:48px 12px; display:grid; justify-items:center; gap:10px; text-align:center; color:var(--el-text-color-secondary); }
.message { display:grid; grid-template-columns:38px minmax(0,1fr) auto; gap:12px; padding:16px 0; border-bottom:1px solid var(--el-border-color-lighter); align-items:center; }
.sender-avatar { width:38px; height:38px; border-radius:12px; display:grid; place-items:center; background:var(--el-color-primary-light-9); color:var(--el-color-primary); font-weight:700; }
.sender { display:flex; align-items:center; gap:10px; color:var(--el-text-color-regular); font-size:12px; }.sender strong { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }.sender span { flex:none;color:var(--el-text-color-secondary); }
.subject { border:0; padding:3px 0; margin:0; background:transparent; text-align:left; font-size:14px; font-weight:600; color:var(--el-text-color-primary); cursor:pointer; width:100%; overflow:hidden;text-overflow:ellipsis;white-space:nowrap; }.subject:hover { color:var(--el-color-primary); }
.message-main p { font-size:12px; overflow:hidden;text-overflow:ellipsis;white-space:nowrap; }
.message-actions { display:flex; align-items:center; gap:4px; }.message-actions .el-button { margin:0; }.message-actions :deep(.el-button span) { gap:5px; }.more { width:100%; }
@media(max-width:900px) {.form-grid{grid-template-columns:1fr 1fr}.form-grid>label:last-child{grid-column:1/-1}}
@media(max-width:600px) {.quick-page{padding:18px 12px 28px}.intro{display:block}.private{margin-top:10px;max-width:none}h1{font-size:26px}.card{padding:15px;border-radius:12px}.form-grid{grid-template-columns:1fr}.form-grid>label:last-child{grid-column:auto}.form-footer{flex-wrap:wrap}.address{padding:12px}.message{grid-template-columns:32px minmax(0,1fr);gap:9px}.sender-avatar{width:32px;height:32px}.message-actions{grid-column:2;justify-content:flex-start}.inbox-header h2{font-size:18px}}
</style>
