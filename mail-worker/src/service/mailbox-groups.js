// Custom sidebar metadata. Never modify upstream account, user, or email rows here.
import BizError from '../error/biz-error.js';

export async function initMailboxGroups(db) {
	await db.batch([
		db.prepare(`CREATE TABLE IF NOT EXISTS custom_mailbox_group (
			id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
			name TEXT NOT NULL COLLATE NOCASE CHECK(length(name) BETWEEN 1 AND 48),
			UNIQUE(user_id, name), UNIQUE(user_id, id))`),
		db.prepare(`CREATE TABLE IF NOT EXISTS custom_mailbox_membership (
			user_id INTEGER NOT NULL, account_id INTEGER NOT NULL, group_id INTEGER NOT NULL,
			PRIMARY KEY(user_id, account_id),
			FOREIGN KEY(user_id, group_id) REFERENCES custom_mailbox_group(user_id, id) ON DELETE CASCADE)`)
	]);
}

const invalid = () => new BizError('Invalid mailbox group / 邮箱分组无效', 400);
const missing = () => new BizError('Mailbox or group no longer available / 邮箱或分组已不存在', 404);
function id(value) {
	if (!Number.isSafeInteger(value) || value <= 0) throw invalid();
	return value;
}
function name(value) {
	if (typeof value !== 'string' || !value.trim() || [...value.trim()].length > 48 || /[\u0000-\u001f\u007f]/u.test(value)) throw invalid();
	return value.trim();
}

export async function listGroups(db, userId) {
	const [groups, membership] = await db.batch([
		db.prepare('SELECT id, name FROM custom_mailbox_group WHERE user_id = ? ORDER BY id').bind(userId),
		db.prepare(`SELECT m.account_id AS accountId, m.group_id AS groupId FROM custom_mailbox_membership m
			JOIN account a ON a.account_id=m.account_id AND a.user_id=m.user_id AND a.is_del=0 WHERE m.user_id=?`).bind(userId)
	]);
	return {groups: groups.results, membership: membership.results};
}

// One action per write avoids overwriting another device's unrelated edits.
export async function updateGroup(db, userId, params) {
	const {action, groupId, accountId} = params ?? {};
	let result;
	if (action === 'create' || action === 'rename') {
		const label = name(params.name);
		if (action === 'create') {
			result = await db.prepare(`INSERT OR IGNORE INTO custom_mailbox_group(user_id,name)
				SELECT ?, ? WHERE (SELECT count(*) FROM custom_mailbox_group WHERE user_id=?) < 64`)
				.bind(userId, label, userId).run();
		} else {
			result = await db.prepare('UPDATE OR IGNORE custom_mailbox_group SET name=? WHERE user_id=? AND id=?')
				.bind(label, userId, id(groupId)).run();
		}
		if (!result.meta.changes) throw new BizError('Name already used, group missing or limit reached / 名称重复、分组不存在或已达数量上限', 409);
	} else if (action === 'delete') {
		// Explicitly clear metadata only, even when a local SQLite build disables foreign keys.
		const [, deleted] = await db.batch([
			db.prepare('DELETE FROM custom_mailbox_membership WHERE user_id=? AND group_id=?').bind(userId, id(groupId)),
			db.prepare('DELETE FROM custom_mailbox_group WHERE user_id=? AND id=?').bind(userId, groupId)
		]);
		if (!deleted.meta.changes) throw missing();
	} else if (action === 'move') {
		id(accountId);
		if (groupId === null) {
			await db.prepare('DELETE FROM custom_mailbox_membership WHERE user_id=? AND account_id=?').bind(userId, accountId).run();
		} else {
			result = await db.prepare(`INSERT INTO custom_mailbox_membership(user_id, account_id, group_id)
				SELECT a.user_id, a.account_id, g.id FROM account a JOIN custom_mailbox_group g ON g.user_id=a.user_id
				WHERE a.user_id=? AND a.account_id=? AND a.is_del=0 AND g.id=?
				ON CONFLICT(user_id, account_id) DO UPDATE SET group_id=excluded.group_id`)
				.bind(userId, accountId, id(groupId)).run();
			if (!result.meta.changes) throw missing();
		}
	} else {
		throw invalid();
	}
	return listGroups(db, userId);
}

// Batch is transactional: if the group was deleted or belongs to another user,
// the composite foreign key rejects the membership and rolls back the new address.
export async function insertGroupedAccount(db, userId, email, accountName, groupId) {
	const gid = id(groupId);
	const group = await db.prepare('SELECT id FROM custom_mailbox_group WHERE user_id=? AND id=?')
		.bind(userId, gid).first();
	if (!group) throw missing();
	const [created] = await db.batch([
		db.prepare('INSERT INTO account(email, name, user_id) VALUES (?, ?, ?) RETURNING account_id')
			.bind(email, accountName, userId),
		db.prepare(`INSERT INTO custom_mailbox_membership(user_id, account_id, group_id)
			SELECT user_id, account_id, ? FROM account WHERE user_id=? AND email=? COLLATE NOCASE AND is_del=0`)
			.bind(gid, userId, email)
	]);
	return created.results[0].account_id;
}
