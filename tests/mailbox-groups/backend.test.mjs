// Standalone integration against SQLite. No Cloudflare bindings, network or real messages.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { DatabaseSync } from 'node:sqlite'
import { initMailboxGroups, listGroups, updateGroup, insertGroupedAccount } from '../../mail-worker/src/service/mailbox-groups.js'

async function fixture() {
  const sql = new DatabaseSync(':memory:')
  sql.exec(`CREATE TABLE account(account_id INTEGER PRIMARY KEY, user_id INTEGER, is_del INTEGER DEFAULT 0, email TEXT COLLATE NOCASE UNIQUE, name TEXT);
    INSERT INTO account(account_id,user_id,is_del) VALUES(1,11,0),(2,11,0),(3,22,0),(4,11,1);
    CREATE TABLE email(id INTEGER PRIMARY KEY, account_id INTEGER);
    INSERT INTO email VALUES(100,1),(101,2);`)
  const db = {
    prepare(query) {
      const stmt = sql.prepare(query)
      let params = []
      return {
        bind(...values) { params = values; return this },
        first() { return stmt.get(...params) },
        run() { return stmt.columns().length ? {results: stmt.all(...params)} : {meta: stmt.run(...params)} }
      }
    },
    batch(stmts) {
      sql.exec('BEGIN')
      try { const result = stmts.map(s => s.run()); sql.exec('COMMIT'); return result }
      catch (e) { sql.exec('ROLLBACK'); throw e }
    }
  }
  await initMailboxGroups(db)
  await initMailboxGroups(db)
  return {db, sql, act: (body, owner=11) => updateGroup(db, owner, body)}
}

test('new install is ungrouped; two devices see create, move, ungroup, rename and delete without changing any existing mail', async () => {
  const {db, sql, act} = await fixture()
  assert.deepEqual(await listGroups(db, 11), {groups:[], membership:[]})
  const {groups:[g]} = await act({action:'create', name:'  Daily  '})
  assert.equal(g.name, 'Daily')
  await act({action:'move', accountId:1, groupId:g.id})
  assert.equal((await listGroups(db,11)).membership[0].groupId, g.id)
  await act({action:'rename', groupId:g.id, name:'Gmail 转发'})
  await act({action:'move', accountId:1, groupId:null})
  assert.equal((await listGroups(db,11)).membership.length, 0)
  await act({action:'move', accountId:2, groupId:g.id})
  await act({action:'delete', groupId:g.id})
  assert.deepEqual(await listGroups(db,11), {groups:[], membership:[]})
  assert.equal(sql.prepare('SELECT COUNT(*) n FROM account').get().n, 4)
  assert.equal(sql.prepare('SELECT COUNT(*) n FROM email').get().n, 2)
})
test('groups and memberships are owner-scoped; foreign or deleted addresses are not eligible', async () => {
  const {act,db} = await fixture()
  const g=(await act({action:'create',name:'Daily'})).groups[0].id
  await act({action:'create',name:'Daily'},22)
  for (const accountId of [3, 4, 99]) await assert.rejects(act({action:'move',groupId:g,accountId}))
  await act({action:'move',groupId:g,accountId:1})
  for (const action of ['rename','delete','move'])
    await assert.rejects(act({action,name:'New',groupId:g,accountId:3},22))
  await act({action:'move',groupId:null,accountId:1},22)
  assert.equal((await listGroups(db,11)).membership.length,1)
  assert.equal((await listGroups(db,22)).membership.length,0)
})
test('duplicate/invalid names, bad IDs and group cap do not corrupt existing state', async () => {
  const {act,db} = await fixture()
  for(const name of ['', ' ', 'x'.repeat(49),'a\nb',123]) await assert.rejects(act({action:'create',name}))
  await act({action:'create',name:'X'})
  await assert.rejects(act({action:'create',name:'x'}))
  await assert.rejects(act({action:'move',groupId:'no',accountId:1}))
  for(let i=1;i<64;i++) await act({action:'create',name:String(i)})
  await assert.rejects(act({action:'create',name:'65th'}))
  assert.equal((await listGroups(db,11)).groups.length,64)
})

test('create grouped mailbox atomically and keep other groups and mail unchanged', async () => {
  const {db,sql,act}=await fixture()
  const own=(await act({action:'create',name:'Personal'})).groups[0].id
  const foreign=(await act({action:'create',name:'Foreign'},22)).groups[0].id
  const accountId=await insertGroupedAccount(db,11,'example@example.com','example',own)
  assert.deepEqual((await listGroups(db,11)).membership.map(x=>({...x})),[{accountId,groupId:own}])
  assert.equal(sql.prepare('SELECT email FROM account WHERE account_id=?').get(accountId).email,'example@example.com')
  for (const groupId of [foreign,999,0,'bad']) {
    await assert.rejects(insertGroupedAccount(db,11,'rejected@example.net','rejected',groupId))
  }
  await assert.rejects(insertGroupedAccount(db,11,'EXAMPLE@example.com','duplicate',own))
  assert.equal(sql.prepare('SELECT count(*) n FROM account').get().n,5)
  assert.equal(sql.prepare('SELECT count(*) n FROM email').get().n,2)
})
test('D1 batch rolls back created mailbox if group disappears after validation', async () => {
  const {db,sql,act}=await fixture()
  const groupId=(await act({action:'create',name:'Gone'})).groups[0].id
  const original=db.batch.bind(db)
  db.batch=stmts=>{
    sql.prepare('DELETE FROM custom_mailbox_group WHERE id=?').run(groupId)
    return original(stmts)
  }
  await assert.rejects(insertGroupedAccount(db,11,'race@example.com','race',groupId))
  assert.equal(sql.prepare('SELECT count(*) n FROM account').get().n,4)
})
