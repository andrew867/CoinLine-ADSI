# Bootstrap handset process ownership

**Status: the Linux listener race was reproduced, the fix passed 20 actual lifecycle cycles, and the original hosted bootstrap/SIP/restart/closure workflow passed. Windows and final release pairing remain separate.**

The [candidate at head `aeb3770`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46469316660) failed the unchanged listener-closure assertion in `tests/live_bootstrap.py`. The launcher had exited, but a TCP connection to the handset console still succeeded. That failed run is retained separately from earlier passing candidates.

`bootstrap.py view` used a synchronous child process for the HTTP handset. On POSIX, terminating their process group can allow the launcher to exit before the child has finished closing its listener. Waiting only for the launcher therefore did not establish listener closure.

The ordering was reproduced with the actual bootstrap and HTTP server in an isolated Linux container with no network access, Docker Engine socket or SIP call. After HTTP readiness, the owned child was paused, then its group was terminated. The launcher exited with signal 15 while the child still owned an accepting socket. This deliberate scheduling control demonstrates the race; it is distinct from the naturally occurring hosted failure. The child was resumed and stopped during cleanup. The reproduction report SHA-256 is `3768e414ed2cfb61ddfacb26c3d7e214ca745052d2d2bedef4f5ec30030564dc`.

The POSIX branch now replaces the launcher with the view using `execvpe`, preserving the selected working directory, arguments and isolated environment. The foreground PID owns the listener, so waiting for that process observes its socket closure. The existing Windows branch is unchanged. No protocol timing, termination deadline or closure assertion was relaxed.

`tests/live_view_lifecycle.py` executed 20 real bootstrap/view launches in the isolated Linux environment. Every cycle reached HTTP readiness, confirmed that the foreground PID was the view without an intermediate child, terminated the group, waited for that process and immediately verified that the listener no longer accepted connections. The report SHA-256 is `7dfdeaecf0153553204cc3395836c221747a88547d071520423c8794c02b2356`.

The candidate runner selects this `/proc`-based lifecycle test on Linux and still runs the original bootstrap/browser-handset navigation, restart and teardown workflow on every host. On another host the Linux-only check is explicitly recorded as not applicable, without inserting a passing result or skipping that host's real bootstrap/SIP/closure checks. Its sanitized lifecycle report is collected separately from generated configuration and process logs. Passing the isolated lifecycle test does not substitute for actual SIP, the original failed workflow, final source/image qualification or Windows launcher acceptance. Existing nominated bank and media services were unchanged.

## Hosted original-workflow qualification

The [POSIX fix candidate](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46472970239) completed successfully. The [platform-selection correction](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46476657737) also completed successfully, retaining both the Linux lifecycle test and original real bootstrap/SIP/restart/closure workflow. The naturally failing runs remain separate evidence.

For the latter run, tested source is `73c80026c67a138246fa4fc104ced0589042e0e6`, candidate manifest SHA-256 `a20c5bba213c98c81f7c64dff8e7c7f3f58c4b52bae8fb593787e5e97554ac46`. All 27 selected functional results passed, including handset process lifecycle and fresh bootstrap/restart. The functional report SHA-256 is `9bbd77735f6286811dc89cbcbb43407eb6730511f7f589c8634ae2a0cde98e49`; the 20-cycle lifecycle report SHA-256 is `472fc8b0e3d5c22360074fe2e143e1f4f24076bf3734c28da3c97e92c5429b74`.

Its independent retained-image import/install also passed actual fresh bootstrap, console access, InfoLine and synthetic in-memory banking calls with no stranded channels. Import report SHA-256 is `e118e1d590ab781eed9214ca0503c62cd237d65cbb8861e4bab3652a1b25ee0f`; install report SHA-256 is `5be71921464257e2c4f9e5f3726bf491474129bf7511bdc6c6ab2bc1a9a78861`. This does not substitute for the separately qualified external bank, native firmware, Windows host or distribution approval.
