# Moving to a server

1. Provision the approved server separately. Use an encrypted persistent volume, restricted operator accounts, monitored disk space, a supported Docker engine and Compose. Keep time synchronised. Record region and any processing terms before moving personal information.
2. Quiesce local edits and collectors that write to the destination database. Run the complete backup procedure and compare SHA-256 at source and destination over an authenticated encrypted channel. Keep the earlier installation offline and intact.
3. Restore to a new staging directory. Mount the restored protected tree read-only and copy the restored database and editions tree into the data volume with ownership restricted to the service account. Invalidate sessions and reset codes during transfer. Do not include an old demonstration database. Restore no credentials to Git.
4. Start on loopback, check health, compare object counts and publication file hashes, confirm historical lookup and run role-isolation checks. Set the approved HTTPS origin and complete the domain procedure. Only then route traffic to the new host.
5. Draining and rollback require a single writable copy. Stop the new writer, export subsequent changes for reconciliation, redirect to the last verified installation and confirm login and downloads. Retain the unsuccessful state for investigation. Avoid creating two histories by running simultaneous writable instances.

Record the operator, UTC cut-over time, software and database versions, source manifest, health result and rollback decision. Recovery time and permitted loss are operational targets requiring a real rehearsal on the selected server.
