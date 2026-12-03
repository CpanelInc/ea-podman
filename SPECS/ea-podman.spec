Name:           ea-podman
Version:        1.0
# Doing release_prefix this way for Release allows for OBS-proof versioning, See EA-4552 for more details
%define release_prefix 39
Release:        %{release_prefix}%{?dist}.cpanel
Summary:        Bring in podman and helpers for container based EA4 packages
License:        GPL
Group:          System Environment/Libraries
URL:            http://www.cpanel.net
Vendor:         cPanel, Inc.
BuildRoot:      %{_tmppath}/%{name}-%{version}-%{release}-buildroot
Requires:       podman-docker >= 3
Requires:       systemd-container
%if 0%{?rhel} >= 7
Requires: ea-podman-repo
%endif

AutoReqProv:    no

Source0:        ea-podman.pl
Source1:        subids.pm
Source2:        util.pm

Source5:       pkg.postinst
Source6:       pkg.prerm
Source8:       PodmanHooks.pm
Source9:       pkg.preinst
Source10:      _update-public-hub-to-internal-hub
Source11:      pkg.posttrans
Source12:      Cpanel-API-EAPodman.pm

# OpenAPI documents for the EAPodman UAPI verbs; shipped next to the module in
# /usr/local/cpanel/Cpanel/API/ as <Module>-<method>.openapi.yaml (CPANEL-54143).
Source13:      EAPodman-list.openapi.yaml
Source14:      EAPodman-install.openapi.yaml
Source15:      EAPodman-upgrade.openapi.yaml
Source16:      EAPodman-uninstall.openapi.yaml
Source17:      EAPodman-start.openapi.yaml
Source18:      EAPodman-stop.openapi.yaml
Source19:      EAPodman-restart.openapi.yaml
Source20:      EAPodman-status.openapi.yaml
Source21:      EAPodman-cmd.openapi.yaml

# Install-time hook for the cpanel-webapp-plugin: moves a staged web
# application into its new container's directory (--webapp-dir, CPANEL-54441).
Source22:      webapp-dir-setup

# Boot-time sweep that starts the per-user systemd managers rootless podman
# needs. Only actually necessary where `user@.service` is masked (CageFS 7.6.39+
# / CloudLinux CLOS-4517), but it is a cheap no-op everywhere else. (EA4-319)
Source23:      ea-podman-user-managers.service

# The root-side actions, as an in-process cpsrvd admin module. Replaces the
# bin/admin/Cpanel/ea_podman script under the same call name, so nothing that
# calls in changes; lets the CLI ship uncompiled (no perlcc). (EA4-315)
Source24:      Cpanel-Admin-Modules-Cpanel-ea_podman.pm

# The ea_podman feature that gates creating and running containers. Enabled
# for every account until an administrator disables it. (EA4-315)
Source25:      ea-podman.addonfeature

%description
Ensures container based EA4 packages have podman available as well as any common helpers.

%build
echo "Nothing to build"

%pre

%include %{SOURCE9}

%preun

%include %{SOURCE6}

%install
mkdir -p %{buildroot}/usr/local/cpanel/scripts
ln -s /opt/cpanel/ea-podman/bin/ea-podman %{buildroot}/usr/local/cpanel/scripts/ea-podman

mkdir -p %{buildroot}/usr/local/cpanel/Cpanel/API
install %{SOURCE12} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman.pm

# OpenAPI documents for the EAPodman UAPI verbs, shipped alongside the module.
install -p -m 0644 %{SOURCE13} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-list.openapi.yaml
install -p -m 0644 %{SOURCE14} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-install.openapi.yaml
install -p -m 0644 %{SOURCE15} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-upgrade.openapi.yaml
install -p -m 0644 %{SOURCE16} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-uninstall.openapi.yaml
install -p -m 0644 %{SOURCE17} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-start.openapi.yaml
install -p -m 0644 %{SOURCE18} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-stop.openapi.yaml
install -p -m 0644 %{SOURCE19} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-restart.openapi.yaml
install -p -m 0644 %{SOURCE20} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-status.openapi.yaml
install -p -m 0644 %{SOURCE21} %{buildroot}/usr/local/cpanel/Cpanel/API/EAPodman-cmd.openapi.yaml

mkdir -p %{buildroot}/opt/cpanel/ea-podman/bin
install %{SOURCE0} %{buildroot}/opt/cpanel/ea-podman/bin/ea-podman.pl
# The CLI itself, uncompiled. The same script under the path everything
# already calls (EA4 packages' prerm, /scripts/ea-podman). (EA4-315)
install -m 0755 %{SOURCE0} %{buildroot}/opt/cpanel/ea-podman/bin/ea-podman
install %{SOURCE10} %{buildroot}/opt/cpanel/ea-podman/bin/_update-public-hub-to-internal-hub

mkdir -p %{buildroot}/opt/cpanel/ea-podman/lib/ea_podman
install %{SOURCE1} %{buildroot}/opt/cpanel/ea-podman/lib/ea_podman/subids.pm
install %{SOURCE2} %{buildroot}/opt/cpanel/ea-podman/lib/ea_podman/util.pm

cp -f %{SOURCE8} .

mkdir -p %{buildroot}/usr/local/cpanel/Cpanel/Admin/Modules/Cpanel
install -p -m 0644 %{SOURCE24} %{buildroot}/usr/local/cpanel/Cpanel/Admin/Modules/Cpanel/ea_podman.pm

mkdir -p %{buildroot}/usr/local/cpanel/whostmgr/addonfeatures
install -p -m 0644 %{SOURCE25} %{buildroot}/usr/local/cpanel/whostmgr/addonfeatures/ea_podman

install %{SOURCE22} %{buildroot}/opt/cpanel/ea-podman/webapp-dir-setup

mkdir -p %{buildroot}/var/cpanel/perl5/lib
install -p %{SOURCE8} %{buildroot}/var/cpanel/perl5/lib/PodmanHooks.pm

mkdir -p %{buildroot}/usr/lib/systemd/system
install -p -m 0644 %{SOURCE23} %{buildroot}/usr/lib/systemd/system/ea-podman-user-managers.service

echo "{}" > %{buildroot}/opt/cpanel/ea-podman/registered-containers.json

%post

%include %{SOURCE5}

%posttrans

%include %{SOURCE11}

%clean
rm -rf %{buildroot}

%files
/opt/cpanel/ea-podman/
# Transient runtime files created under the packaged dir at runtime; not
# shipped, but declared so rpm -e/prune knows to drop them. (`user@.service`
# mask window bookkeeping, EA4-319.)
%ghost /opt/cpanel/ea-podman/user-manager-mask.lock
%ghost /opt/cpanel/ea-podman/user-manager-mask.state
/usr/local/cpanel/scripts/ea-podman
%attr(0755,root,root) /opt/cpanel/ea-podman/bin/ea-podman
%attr(0644,root,root) /usr/local/cpanel/Cpanel/Admin/Modules/Cpanel/ea_podman.pm
%attr(0644,root,root) /usr/local/cpanel/whostmgr/addonfeatures/ea_podman
%attr(0600,root,root) /opt/cpanel/ea-podman/registered-containers.json
%attr(0700,root,root) /opt/cpanel/ea-podman/bin/_update-public-hub-to-internal-hub
%attr(0755,root,root) /opt/cpanel/ea-podman/webapp-dir-setup
%attr(0755, root, root) /var/cpanel/perl5/lib/PodmanHooks.pm
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman.pm
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-list.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-install.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-upgrade.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-uninstall.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-start.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-stop.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-restart.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-status.openapi.yaml
%attr(0644, root, root) /usr/local/cpanel/Cpanel/API/EAPodman-cmd.openapi.yaml
%attr(0644, root, root) /usr/lib/systemd/system/ea-podman-user-managers.service

%changelog
* Tue Nov 24 2026 Brian Mendoza <brian.mendoza@webpros.com> - 1.0-39
- CPANEL-55087: Log a --webapp-dir container to logs/app.log in its own
  container directory

* Wed Oct 28 2026 Dan Muey <daniel.muey@webpros.com> - 1.0-38
- EA4-360: Die early when user namespaces are unavailable; recommend cgroup v2
  (except on CloudLinux 8)

* Mon Oct 19 2026 Jared Wright <jared.wright@webpros.com> - 1.0-37
- EA4-339: Keep the PodmanHooks cPanel hooks registered across RPM upgrades,
  reinstalls and downgrades

* Thu Oct 15 2026 Dan Muey <daniel.muey@webpros.com> - 1.0-36
- EA4-344: catch port assignment failures

* Fri Oct 09 2026 Jared Wright <jared.wright@webpros.com> - 1.0-35
- CPANEL-55949: Re-point web application proxies at the end of a user-run
  restore, so an account whose container ports were reassigned comes back
  serving instead of 503ing until the wiring is repaired by hand

* Wed Oct 07 2026 Brian Mendoza <brian.mendoza@webpros.com> - 1.0-34
- CPANEL-57396: Stop the pkgacct hook tarring `~/ea-podman.d` into
  `~/ea-podman-backups`, which put every container's files in an account backup
  up to four times and left tarballs in the user's quota; it now writes only the
  small `ea_podman_backup_<user>.json` manifest, and `ea-podman restore
  --verify` with no tarball rebuilds from it and the restored `~/ea-podman.d`,
  leaving registered containers alone. `ea-podman backup` and `restore
  <tarball>` are unchanged, and tarballs left by earlier pkgacct runs are safe to
  delete.

* Wed Oct 07 2026 Chris Castillo <chris.castillo@webpros.com> - 1.0-33
- CPANEL-57608: Release the host ports an install reserved when it fails, so a
  retry no longer ends up with a second port while the Web App reverse proxy
  stays wired to the first, which nothing listens on

* Mon Oct 05 2026 Julian Brown <julian.brown@webpros.com> - 1.0-32
- EA4-315, EA4-321, EA4-335: Replace the ea_podman adminbin with an in-process
  admin module and ship the ea-podman CLI uncompiled (no more perlcc); route
  jailshell and CageFS CLI commands through admin actions instead of a
  full-access API token, removing the MINT_API_TOKEN and REVOKE_API_TOKEN
  actions; add the ea_podman feature; start each account's user systemd
  manager from a unit file of its own instead of unmasking and remasking
  `user@.service`, which on systemd 252 (CloudLinux 9, AlmaLinux 9) tore down
  the runtime directory of every running manager and left rootless containers
  with no session bus; and report why `podman create` failed, such as running
  out of disk quota, instead of only "Failed to create container"

* Tue Sep 22 2026 Julian Brown <julian.brown@webpros.com> - 1.0-31
- EA4-325: Make `ea-podman upgrade` skip a recreate when nothing has moved,
  recreate a container whose backup failed to come back up or whose create
  failed without deregistering it or releasing its ports, and still recreate a
  web app published on every interface so it picks up EA4-327's loopback-only
  binding; make `upgrade_containers` and the EAPodman UAPI report a failed
  container, backup, restore, or start/restart instead of exiting 0 or always
  reporting success; add a new `ea-podman clean` that lists and (with
  `--run`) removes leftover `<container>.bak` directories, working correctly
  as root without allocating subuid/subgid ranges for every account or
  reporting an unexamined directory's size as 0 bytes; and fix the trailing
  newline on `ea-podman list`'s image name and the manifest filename named in
  `ea-podman backup`/`restore` help

* Fri Sep 18 2026 Chris Castillo <chris.castillo@webpros.com> - 1.0-30
- EA4-327: Bind web app container ports to loopback only

* Thu Sep 17 2026 Heekyoung Park <heekyoung.park@webpros.com> - 1.0-29
- EA4-324: Lock the package-upgrade registry snapshot/restore

* Mon Sep 14 2026 Dan Muey <daniel.muey@webpros.com> - 1.0-28
- CPANEL-55337: Add container name guards to register-upgrade

* Tue Sep 03 2026 Dan Muey <daniel.muey@webpros.com> - 1.0-27
- EA4-319: Add compatibility for cagefs 7.6.39

* Mon Aug 17 2026 Jared Wright <jared.wright@webpros.com> - 1.0-26
- CPANEL-55871: Give generated container units sane restart defaults, so a
  container that crashes on start gets three real retries instead of five in
  half a second, and a deliberate stop is not recorded as a failure
- CPANEL-55871: Clear a container unit's failed state on start, stop, restart,
  and install/upgrade, so the new five minute retry window cannot refuse to
  start a container the user just fixed

* Fri Aug 14 2026 Julian Brown <julian.brown@webpros.com> - 1.0-25
- CPANEL-55825: Do not set the container's internal hostname to the
  container name, since the kernel rejects hostnames over 64 bytes and a
  legal app name can produce a longer container name than that

* Thu Jul 30 2026 Dan Muey <daniel.muey@webpros.com> - 1.0-24
- CPANEL-55143: Misc improvements for wider usage and future plans
- CPANEL-55350: Run tar via list-form system() and validate the restore tarball path
- CPANEL-55336: Add additional container name sanity checks
- CPANEL-55342: Serialize container registry writes under one exclusive lock
- CPANEL-55337: Verify the target container belongs to the user for deregistration
- CPANEL-55335: Allocate subuid/subgid ranges under one exclusive lock and
  refuse to run an account whose range is not exclusively its own
- CPANEL-55309: Never linger an account that has no containers, and release a
  linger ea-podman enabled once the account has no containers left

* Tue Jul 28 2026 Dan Muey <daniel.muey@webpros.com> - 1.0-23
- EA4-295: Make operationId on EA4Podman API more MCP friendly

* Mon Jul 20 2026 Dan Muey <daniel.muey@webpros.com> - 1.0-22
- CPANEL-54441: move staged dir to container dir && add webapp to podman registry

* Tue Jul 14 2026 Julian Brown <julian.brown@webpros.com> - 1.0-21
- CPANEL-54672: Fall back to the EAPodman UAPI bridge when a direct CLI call
  can't see its own rootless runtime directory (CageFS + unrestricted shell)

* Mon Jul 13 2026 Julian Brown <julian.brown@webpros.com> - 1.0-20
- CPANEL-54037: Support jailshell and CageFS accounts through an EAPodman UAPI extension
- CPANEL-54143: Ship EAPodman UAPI OpenAPI documents
- CPANEL-54360: Add the EAPodman `cmd` verb — run a one-shot command in a container

* Fri Sep 19 2025 Dan Muey <daniel.muey@webpros.com> - 1.0-19
- EA4-125: Add `testbin` subcommand and add re-compile check to UPCP install module

* Tue Feb 11 2025 Dan Muey <daniel.muey@webpros.com> - 1.0-18
- ZC-12610: Add compat layer for ULC function that was removed

* Wed Jun 19 2024 Brian Mendoza <brian.mendoza@cpanel.net> - 1.0-17
- ZC-11748: Require systemd-container to allow management via WHM terminal

* Fri Oct 20 2023 Julian Brown <julian.brown@cpanel.net> - 1.0-16
- ZC-11296: Silence warning about insufficient UID/GID's.

* Mon Sep 25 2023 Julian Brown <julian.brown@cpanel.net> - 1.0-15
- ZC-11180: Make changes to allow pkgacct to backup a users containers

* Fri Sep 01 2023 Julian Brown <julian.brown@cpanel.net> - 1.0-14
- ZC-10612: Add container name to output, and add better messaging when ea-podman package is not installed

* Mon Jun 12 2023 Brian Mendoza <brian.mendoza@cpanel.net> - 1.0-13
- ZC-10958: Fix issue when uninstalling container packages when user doesn't exist anymore

* Fri Jun 02 2023 Julian Brown <julian.brown@cpanel.net> - 1.0-12
- ZC-10956: Revert newuidmap changes

* Fri Feb 03 2023 Julian Brown <julian.brown@cpanel.net> - 1.0-11
- ZC-10667: Change perms for nuewuidmap for Rocky 9

* Tue Oct 04 2022 Dan Muey <dan@cpanel.net> - 1.0-10
- ZC-10348: Updates for Alma 9 support

* Fri Jul 22 2022 Brian Mendoza <brian.mendoza@cpanel.net> - 1.0-9
- ZC-10113: Persist image name to registered-containers.json

* Wed Jul 13 2022 Cory McIntire <cory@cpanel.net> - 1.0-8
- EA-10834: Rolling “ea-podman” back to “547d2ef67731ef65145dd384c32ade79018f8180”: accidental merge to production

* Thu Jun 02 2022 Dan Muey <dan@cpanel.net> - 1.0-7
- ZC-9993: Add script for dev/QA/smold4r to be able to test against internal docker hub

* Mon Apr 25 2022 Julian Brown <julian.brown@cpanel.net> - 1.0-6
- ZC-9877: Add backup/restore sub commands, and manage backup exclude file
- ZC-9909: Add /scripts/removeacct Hook

* Mon Apr 11 2022 Dan Muey <dan@cpanel.net> - 1.0-5
- ZC-9925: cleanup /opt/cpanel/ea-podman/bin/ea-podman on all systems, not just apt based ones
- ZC-9916: Do not rely on perlcc symlink since it can be missing
- ZC-9917: if users can see each others' processes give advice about how to address that
- ZC-9917: make ~/ea-podman.d and ~/ea-podman.d/<CONTAINER-DIR> inaccessible to other users

* Mon Apr 04 2022 Julian Brown <julian.brown@cpanel.net> - 1.0-4
- ZC-9887: Fix error message for command list
           Fixed a bug in hooks on remove user

* Fri Mar 25 2022 Julian Brown <julian.brown@cpanel.net> - 1.0-3
- ZC-9873: Implement upgrade_containers command.

* Wed Jan 19 2022 Dan Muey <dan@cpanel.net> - 1.0-2
- ZC-9651: Require podman be minimum v3

* Wed Jan 12 2022 Daniel Muey <dan@cpanel.net> - 1.0-1
- ZC-9618: Initial version
