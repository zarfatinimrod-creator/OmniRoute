# Outside watcher (backlog 94, owner's answer א on 2026-12-23)

The owner chose option א of backlog 94: a scheduled task that starts a fresh session on every firing, reads the
time of the branch's last commit, and alerts him when it is older than the normal gap between slots. It does not
depend on the trader session's worker, so it would have caught both outages (2026-12-02..06 and 2026-12-09..13).

- Schedule: `CRON_TZ=Asia/Jerusalem 17 9,17,18,19,20,21,22 * * *`. That is seven checks a day, all outside the
  owner's quiet hours (23:00-08:00 Israel time). An outage that starts after 22:17 Israel time is caught at 09:17.
- Each firing is a fresh session in the trader's environment. It is read-only: no commit (a commit would hide the
  outage it watches for), no trade, no engine start or stop, no message to another session.
- Alert channel: the bot's ntfy channel (`aitrader.notify.send`, the topic comes from the environment). Then the
  session's PushNotification tool when it has one. The task's own completion push is on as a third backup.
- The prompt below is the stored prompt of the task. Change it only through this file and update_trigger.

## Rule
- In market hours (a New York session day, New York time 09:45-16:30): stale when the head commit is older than
  150 minutes. The watchdog slots commit about every 30 minutes, so 150 minutes is several missed slots. It also
  covers an early close at 13:00 New York, after which the slots stop committing until the close slot.
- Otherwise: stale when no commit came after the newest daily crypto anchor (00:12, 01:07 or 06:03 UTC) that is at
  least 60 minutes in the past. The crypto slots run every day, weekends and holidays too, and each one commits.

## Stored prompt

```
PROMPT_PLACEHOLDER
```
