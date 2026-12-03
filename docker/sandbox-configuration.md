# CodePilot AI Docker Sandbox Configuration

Every sandbox execution runs with the following container isolation flags enforced in `backend/app/services/docker_sandbox.py`:

- `--network=none`: Disables all outbound and inbound network access.
- `--user=10001:10001`: Executes as non-root `sandboxuser` inside the container.
- `--cpus=0.5`: Caps CPU allocation to prevent CPU starvation.
- `--memory=128m --memory-swap=128m`: Hard RAM and swap cap.
- `--pids-limit=64`: Prevents fork bombs.
- `--read-only`: Mounts root filesystem read-only.
- `--cap-drop=ALL --security-opt=no-new-privileges:true`: Drops all Linux capabilities and blocks privilege escalation.
- `--tmpfs=/tmp:rw,noexec,nosuid,size=32m`: Provides only a small non-executable `/tmp` for pytest cache.
- `-v <tempdir>:/workspace:ro`: Mounts only the ephemeral single-session workspace read-only.
- Timeout & cleanup: Host subprocess timeout triggers `docker rm -f <container>` to terminate infinite loops immediately, and `tempfile.TemporaryDirectory` cleans up temporary files.
- Secret isolation: No backend environment variables (`LLM_API_KEY`, DB credentials) or Docker socket are mounted into the sandbox container.
