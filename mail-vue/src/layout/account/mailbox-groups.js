import { computed, ref } from 'vue'
import http from '@/axios'
import { ElMessageBox } from 'element-plus'

// Account order, selection, pinning and pagination stay with the original sidebar.
export function useMailboxGroups(accounts, userId, t) {
  const groups = ref([])
  const membership = ref(new Map())
  const ready = ref(false)
  const busy = ref(false)
  const collapsed = ref(new Set())
  const storageKey = 'cloud-mail:group-folds:' + userId
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || '[]')
    if (Array.isArray(saved)) collapsed.value = new Set(saved.filter(Number.isSafeInteger))
  } catch { /* Storage may be unavailable in private browsing. */ }

  const sections = computed(() => {
    const result = new Map(groups.value.map(g => [g.id, {...g, accounts: []}]))
    result.set(0, {id: 0, name: t('groupUnsorted'), accounts: []})
    for (const item of accounts) (result.get(membership.value.get(item.accountId)) || result.get(0)).accounts.push(item)
    return [...result.values()]
  })
  let request = 0
  function apply(data) {
    groups.value = data.groups
    membership.value = new Map(data.membership.map(m => [m.accountId, m.groupId]))
    ready.value = true
  }
  async function load() {
    const seq = ++request
    try {
      const data = await http.get('/account/groups')
      if (seq === request) apply(data)
    } catch { /* Ordinary mailbox navigation remains available when metadata fails. */ }
  }
  async function save(body) {
    if (busy.value) return false
    busy.value = true
    const seq = ++request
    try {
      const data = await http.put('/account/groups', body)
      if (seq === request) apply(data)
      return true
    } catch {
      await load()
      return false
    } finally { busy.value = false }
  }
  function toggle(groupId) {
    const set = new Set(collapsed.value)
    if (set.has(groupId)) set.delete(groupId)
    else set.add(groupId)
    const ids = new Set([0, ...groups.value.map(g => g.id)])
    collapsed.value = new Set([...set].filter(id => ids.has(id)))
    try { localStorage.setItem(storageKey, JSON.stringify([...collapsed.value])) } catch { /* Optional. */ }
  }
  async function edit(group) {
    let res
    try {
      res = await ElMessageBox.prompt(t('groupName'), t(group ? 'groupRename' : 'groupCreate'), {
        inputValue: group?.name || '', inputValidator: text => !!text?.trim() && [...text.trim()].length <= 48,
        inputErrorMessage: t('groupNameLimit'), confirmButtonText: t('save'), cancelButtonText: t('cancel')
      })
    } catch { return }
    await save({action: group ? 'rename' : 'create', groupId: group?.id, name: res.value.trim()})
  }
  async function removeGroup(group) {
    try {
      await ElMessageBox.confirm(t('groupDeleteHint', {name: group.name}), t('groupDelete'), {
        type: 'warning', confirmButtonText: t('confirm'), cancelButtonText: t('cancel')
      })
    } catch { return }
    await save({action: 'delete', groupId: group.id})
  }
  return {groups, membership, sections, collapsed, ready, busy, toggle, edit, removeGroup, load, save}
}
