# Container based EA4 packages

## Target Audiences

1. Maintenance and security teams
2. Training and technical support
3. Managers and other internal key stakeholders
4. Future project/feature owners/maintainers

## Detailed Summary

Obviously containers offer users (and developers) a lot.

## Overall Intent

Containers can do everything, and as such, users have to do everything (i.e. long commands, or complex dockerfile/gitlab-ci.yml/etc).

We want the containers to be easy to manage for the most common things while still allowing them to do complex things outside of the system.

### Must be secure

We use podman because of the docker compatibility without the problem of a user’s container being able to reach back into the host’s root.

We run the containers as the user meaning they can only damage or hack themselves.

### Usability

Make the most common things consistent and simpler to do.

User can still call `podman` and `systclt` however they wish, we just offer a simpler more consistent interface for the common things.

e.g. `ea-podman restart ea-tomcat100.dantest.42` instead of `systemctl --user restart container-ea-tomcat100.dantest.42.service`
* **Note**: they can still do the full `systemctl` if they really really want to.

### Must be simple to maintain container based packages.

The package should supply only what it needs for the tooling to be able to do what it does.

### Must be able to operate on arbitrary images.

This will allow for an almost limitless amount of services (micro and macro), apps, etc without any maintenance on our part.

## Maintainability

Estimate:

1. how much time and resources will be needed to maintain the feature in the future
    * not much, only bugs and new features that users find they need
2. how frequently maintenance will need to happen
    * When ever upstream is updated, automatable by existing tooling.

## Decisions

### Networking

TBD via ZC-9688

### root/user executing

Typically will be run by users but if root wants to do containers they can use the tool also.

If they want to manage containers for users they can use `su` (hint/help output should indicate that).

#### When a container runs as `USER` other than `root` && needs to work with files in `~/ea-podman.d/<CONTAINER-NAME>`

The host user will not be able to see files owned by the container user (and vice vers).

See ZC-9813 for details on how to get that to work.

### Images we use in EA4 container based packages

* We should use the full URL
  * makes it easier to query for updates since we know right off where it came from
* We should only provide “Official Images” or “Verified Publisher”
* We should use `docker.io`
  * that is a popular and trusted registry
  * makes it easier to query for updates with one API
* non-EA4 packages can use whatever registries and images they wish
* The tag we choose should be `{major}.{minor}.{build}` so its easy to work with automatically for us and clear for users.
   * like `1.2.3` w/ no letters or other characters

### Naming

A package should be `ea-{docker-hub-name}{major}{minor}`. This adds consistency and allows us to automatically update it.

To remain unique on the system and support multiple instances of the same image we will:

1. Name containers like `<PKG|NONPKG-NAME>.<USER>.<ID>`
2. Name its service file `~/.config/systemd/user/container-<CONTAINER-NAME>.service`

### Ensuring it is up

Since this is intended for more permanent containers as opposied to one-offs in a CI/CD pipeline we need to monitor containers.

We are going with user level systemd:

1. `Ubic` does not work well with containers (init style scripts).
2. `podman` has a mechanism that makes it dead simple to do.

`podman generate systemd` sets only `Restart=on-failure`, and systemd's defaults
give a container 5 restarts 100ms apart — one that crashes on start burns all
five in half a second and stays `failed`. `generate_container_service()` adds
`%container_unit_directives` to the generated unit: three tries 5s apart in a 5
minute window, plus `SuccessExitStatus=143` so a deliberate stop of a container
whose PID 1 exits on SIGTERM is not a failure. 137 is left out — that is also an
OOM kill.

That only covers a PID 1 that handles SIGTERM; the kernel does not apply default
signal dispositions to PID 1 of a namespace, so one that does not is SIGKILLed by
`podman stop` and exits 137. So `start`/`stop`/`restart` and the install/upgrade
bring-up call `reset_container_unit_failure()` — before a bring-up, since the 5
minute window would otherwise refuse to start a container the user just fixed,
and after a stop, but never after a start, which would hide a real failure from
`status`. (`daemon-reload` happens to clear the window too, but that is systemd's
business, not a documented guarantee.)

### If it needs files on the host

Each instance will have a directory `~/ea-podman.d/<CONTAINER_NAME>/`.

This is referred to here as `<CONTAINERS-HOST-PATH>`

### Container Based Packages

#### Should have its info and logic in `/opt/cpanel/<pkg>`.

Should allow for additional start up options specified in the CLI. Except the ones ea-podman manages.

Those options will be recorded in `<CONTAINERS-HOST-PATH>/ea-podman.json` for later.

0. `pkg-version` should contain the package’s version (including release prefix) w/ no newline. This give us 2 things:
   1. We can bypass the package management system (which is a boon on `dnf` systems since dnf does not play well w/ users (e.g. ZC-9780 and ZC-9770)
   2. Will work on older systems that don’t have newer code.
1. ea-podman.json
```
{
    "ports" : [8080, 0, 4200],
    "image" : "docker.io/library/tomcat:10.0.14",
    "startup" : {
        "-e" : ["CATALINA_OPTS=-Xmx100m", "CATALINA_BASE=/usr/local/tomcat"],
        "-v" : [
            "conf:/usr/local/tomcat/conf",
            "logs:/usr/local/tomcat/logs",
            "webapps:/usr/local/tomcat/webapps",
        ]
    }
}
```
   * `-v` the local path is relative to `<CONTAINERS-HOST-PATH>`
      * e.g. `logs:/usr/local/tomcat/logs` will end up being `-v <CONTAINERS-HOST-PATH>/logs:/usr/local/tomcat/logs`
   * Note: ports and other typical start up flags are done for the user. Flags that should not be set here (in long or short form):
      1. `-p`, `--publish`
      2. `-d`, `--detach`
      3. `-h`, `--hostname`
      4. `--name`
      5. `--rm` and `--rmi` — not used because these are intended to be long lived container and systemd handles this nicely
      6. `--replace` — not used for the same reason as `--rm`
      7. `-i, `--interactive` — same as `--rm`, instead use `ea-podman bash`
      8. `-t`, `--tty` — same as `-i`
2. `ea-podman-local-dir-setup <CONTAINERS-HOST-PATH> [PORT [,PORT, PORT, …]]` — a script that will setup any files the container needs as well as configuring the ports (if needed) in the application itself
   * in the `ports` example above this would be something like 10001, 10002, 10003
   * the end result would be -p `10001:8080 -p 10002:10002 10003:4200` (the `0` means use the hosts port for th econtainer too)
   * Should change into <CONTAINERS-HOST-PATH> to do it works and should die if the directory is not empty.
     * ¿TODO/YAGNI?: ea-podman do both of those things for them. more consistent and less code in setup
3. If `ea-podman-local-dir-setup` needs files it is suggested to keep them in `ea-podman-local-dir-setup.skel` and have your script operate on those.
4. `ea-podman-local-dir-upgrade <CONTAINERS-HOST-PATH> <PKG-VERSION-OF-CONTAINER> <PKG-VERSION-ON-THE-SYSTEM-ATM> [PORT [,PORT, PORT, …]]
   * for the versions, splitting on `[+-]` (limit 2) will get the program version and package release version
5. If `ea-podman-local-dir-upgrade` needs files beyond what setup has it is suggested to keep them in `ea-podman-local-dir-upgrade.skel` and have your script operate on those.
6. `README.md`
   * This should be installed in `/opt/cpanel/<PKG>/README.md` and will be syminked to at `<CONTAINERS-HOST-PATH>/README.md`
      * The `ea-podman-local-dir-*` scripts, nor the user, should use `<CONTAINERS-HOST-PATH>/README.md`. If they do it will be corrected in time.
   * this is used in ZC-9759’s `avail` subcommand
   * This could also be slurped into (or simply linked to) in docs so we avoid duplicating our efforts and maximize the likelihood a user will find it.

#### Updating

1. The `find-latest-version` should use ea4_tool::util::get_docker_hub_newest_release() (see `ea-tomcat100` for an example).
   * This makes container based pkgs consistent until in version lookup (and findable during ZC-9774)
   * This also means naming the package based on docker hub (`ea-{name}{minor sans period}` from `https://registry.hub.docker.com/v2/repositories/{namespace}{name}/tags/{minor}[.<RELEASE>]`)
2. To fully automate updates: the `ea4-tool-post-update` script just needs to update the version in the `image` field of `ea-podman.json`.

ZC-9686: Perhaps the tooling could contain boiler plate scripts that packages can link to like we do w/ PHPs’ find-latest-version.

### Arbitrary Images

Should have start up options specified in the CLI. Except the ones ea-podman manages.

`--cpuser-port=<CONTAINER-PORT>` can be used to specify ports it needs. They will be assigned host ports as described above.

Those options will be recorded in `<CONTAINERS-HOST-PATH>/ea-podman.json` for later.

#### `--webapp-dir` and `--no-start` (install only)

These support the cpanel-webapp-plugin's deploy flow (CPANEL-54441) and are only
valid when installing an arbitrary image (like `-v` itself, they are not
expressible through the EAPodman UAPI):

* `--webapp-dir=<STAGED-DIR>` — after the container is registered and before
  `podman create`, run `/opt/cpanel/ea-podman/webapp-dir-setup <STAGED-DIR>
  <CONTAINERS-HOST-PATH>`: the install-time analog of a package's
  `ea-podman-local-dir-setup` hook. The staged directory is the web
  application's source itself (the zip contents / git clone), and the script
  atomically renames it to `<CONTAINERS-HOST-PATH>/webapp` (nothing is left
  behind at the staged location, and nothing moves unless the whole rename
  succeeds). `webapp/` is therefore the application's source root; everything
  else in the container directory (`ea-podman.json`, etc.) is the system's,
  never the application's. Any `-v`/`--volume` host path at or under the
  staged directory is rewritten to the moved location — both for the `podman
  create` and for the `start_args` recorded in
  `<CONTAINERS-HOST-PATH>/ea-podman.json` that upgrades replay.
  Unlike a package's hook, a failure here aborts the install; if the later
  `podman create` fails, `webapp/` is moved back to the staged location before
  the container directory is removed. `--mount` specs are not rewritten.

  The container's own output is logged beside `webapp/`, in
  `<CONTAINERS-HOST-PATH>/logs/app.log`. The caller cannot name that path,
  because the container name is only chosen during the install, so ea-podman adds
  `--log-driver=k8s-file` and `--log-opt=path=<CONTAINERS-HOST-PATH>/logs/app.log`
  itself, before the image, and creates `logs/` (mode `0700`). Both land in the
  recorded `start_args`, so upgrades and restores replay them, and either one
  recreates `logs/` if it has gone missing. The file is capped with
  `--log-opt=max-size=10m` unless the caller passes its own `max-size`, since it
  counts against the account's quota; any other `--log-opt` the caller passes is
  kept. A caller that already gives
  `--log-driver` or a `--log-opt` path keeps its own logging and gets no `logs/`
  dir; that is what an older cpanel-webapp-plugin does.

  Giving `--webapp-dir` also records `webapp: true` on the container's entry
  in the root-owned registry (`/opt/cpanel/ea-podman/registered-containers.json`);
  every entry registered without it records `webapp: false`. The attribute is
  established at install time only: the value is collapsed to a strict JSON
  boolean before it is written, and an upgrade (or a replayed registration)
  preserves the value already recorded in the registry rather than trusting the
  caller. A restore is the one exception, because there is no entry left to
  preserve it from — every entry was deregistered at the top of the restore, and
  a restore onto a different server never had one — so it comes from the `webapp`
  attribute in the account's backup file instead.

  The `webapp` attribute has nothing to do with systemd lingering — see
  "Lingering" below for that.
* `--no-start` — generate and enable the container's service but skip the
  final start, so the caller can finish preparing the container's directory
  (e.g. build the moved application in place) and start it explicitly.

### Lingering

Rootless containers run under the account's own `systemd --user` manager, which
only survives logout and reboot when the account is lingering. So an account that
has containers must linger — and, per CPANEL-55309, an account that has none must
not, because a server with hundreds of accounts otherwise ends up with hundreds
of idle user managers.

Enabling is decided root-side, in the `ENSURE_USER` adminbin, from the root-owned
container registry: an account gets `loginctl enable-linger` when it has a
container, or when the caller says it is creating its first (`creating => 1`,
which only the `install` front-ends and `perform_user_restore()` pass).
`_ensure_latest_container()` calls `ensure_container_session()` as a backstop, so
a creation path that neglected to say so still ends up with a session.

Disabling is deliberately narrower. `/var/lib/systemd/linger` records *that* an
account lingers, never *who* asked, and an administrator or another product may
have asked for reasons of their own. So `ea-podman` keeps its own record: when
`ENSURE_USER` finds an account not lingering and turns it on, it writes a marker
file per account under `/opt/cpanel/ea-podman/granted-linger`
(`ea_podman::subids::record_linger_grant()`). Two things then have to hold before
`loginctl disable-linger` runs, both in
`ea_podman::util::_user_session_is_releasable()`:

1. the record exists **and** still covers the linger that is in place. Records
   outlive the lingers they were written for, so
   `ea_podman::subids::grant_covers_current_linger()` compares the two marker
   files' mtimes — a systemd marker newer than our record is a linger somebody
   else enabled after ours went away, and is not ours to disable.
2. the account has no registered containers **and** no container directories
   left. The second is belt and braces against a registry that has lost track.

`root` is never released. Nothing sweeps the server looking for accounts to tidy
up, so hosts already affected by CPANEL-55309 need the documented
`loginctl disable-linger` workaround.

Because the record's timestamp is load-bearing, `ensure_user_session()` does not
re-run `enable-linger` for an account that already lingers and whose user manager
is up: systemd re-touches its marker on every `enable-linger`, and that call is on
the path of every `ea-podman` command an account with containers makes. Left in,
it moved the marker past our own record on the first command after the install and
the release never fired again. When the session genuinely does have to be
re-established (a missing runtime dir, CPANEL-54037) an existing grant is
re-recorded so it keeps covering the linger it is for.

**The `cpanel-webapp-plugin` deploy path.** The plugin's `ENSURE_SESSION` admin
function runs `enable-linger` itself, before `Cpanel::WebApps::Podman` calls
`init_user()`, so `ea-podman` never sees that transition and cannot know whether
the lingering it finds is the plugin's or an administrator's. The plugin does
know, and writes the same grant record when its call is what turned lingering on
(`cpanel-plugins`, CPANEL-55309) — after which removing the WebApp gives the
lingering back through the ordinary release path above, and a WebApp deployed onto
an account that was already lingering leaves that lingering alone. Without that
half in place, a WebApp's lingering is simply never released.

**The restore path calls the plugin back.** A restore reassigns every host port
and re-points nothing, so a WebApp's Apache include still names the port from
before the backup and every request 503s forever. Both restore paths (tarball
and manifest-only) therefore end in `_warn_if_ports_changed()`, which asks the
admin module's `REPAIR_WEBAPP_PROXIES` to run the plugin's root-side
`Cpanel::WebApps::Repair::repair_user()` for the caller — once for the whole
restore, because the plugin batches the rewrites into one Apache reload — and
skips the "ports have changed" warning for the containers it reports repaired.
It goes through root because the plugin's own adminbin refuses an uncompiled
caller, which the CLI has been since EA4-315. The call is guarded (file present
→ `require` → `can()`) and its failure is warned about and no more, so the two
packages ship in either order and a restore never fails over a repair
(CPANEL-55949).

## Child Documents

* None
