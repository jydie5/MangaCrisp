# Vertical resume / 縦読みの再開

Compatibility decision: the existing reading_state row remains schema v1,
single-page, at the first visible physical page. Do not repurpose pan or zoom.
On the first vertical save only, add a local table keyed by reading_state.book_id
with a fractional offset from the top of that page. No destructive migration or
user_version bump: old clients can open the same library. One transaction writes
both records. Updating reading_state (including an old client, mark unread or
backup restore) invalidates the adjunct via a trigger. Deleting the state cascades.

Backup JSON v1 remains unchanged: it exports the physical page and single-page
fallback, not this local offset. Restoring a record never applies a stale offset.
With the flag off, resume in single-page mode. With it on, restore the fraction
after sizing the viewport. Do not save the zoom, horizontal pan or gap pixels.

縦読み中の位置は、上端のページ番号とページ内の相対位置として本棚に保存します。
従来のDBと読書記録JSONのバージョンは変更しません。旧版や機能無効時は単ページで
再開します。JSONに含めるのはページ番号までです。復元・未読への変更・別の表示形式での
保存で古い縦位置を破棄します。倍率と横方向の位置は保存しません。
