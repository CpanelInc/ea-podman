#!/usr/local/cpanel/3rdparty/bin/perl

# cpanel - t/SOURCES-util-webapp-log-dir.t        Copyright 2026 WebPros International, LLC
#                                                           All rights reserved.
# copyright@cpanel.net                                         http://cpanel.net
# This code is subject to the cPanel license. Unauthorized copying is prohibited

# A --webapp-dir container logs to logs/app.log in its own container dir. The
# caller cannot name that path (the container name is picked during install),
# so ea-podman adds it, and upgrade and restore replay it from ea-podman.json.

use strict;
use warnings;

use Test::More;
use FindBin;
use File::Temp;
use Path::Tiny   ();
use Cpanel::JSON ();

require "$FindBin::Bin/../SOURCES/util.pm";

my $LOG_DIR = "/home/bob/ea-podman.d/my-app.bob.01/logs";

sub _added {
    my (@args) = @_;
    my $changed = ea_podman::util::_add_webapp_log_args( \@args, $LOG_DIR );
    return ( $changed, \@args );
}

subtest '_add_webapp_log_args inserts the driver and path before the image' => sub {
    my ( $changed, $args ) = _added( "-v", "/x:/app", "--log-opt=max-size=10m", "node:22" );
    ok( $changed, "reports a change" );
    is_deeply(
        $args,
        [ "-v", "/x:/app", "--log-opt=max-size=10m", "--log-driver=k8s-file", "--log-opt=path=$LOG_DIR/app.log", "node:22" ],
        "the image stays last and the caller's own --log-opt is kept"
    );
};

subtest '_add_webapp_log_args leaves a caller-chosen driver or path alone' => sub {
    for my $case (
        [ "--log-driver=journald",                "--log-driver= form" ],
        [ "--log-driver journald",                "--log-driver space form" ],
        [ "--log-opt=path=/home/bob/old/app.log", "--log-opt=path= form" ],
        [ "--log-opt path=/home/bob/old/app.log", "--log-opt space form" ],
    ) {
        my ( $flag, $label ) = @{$case};
        my @given = ( split( / /, $flag ), "node:22" );
        my ( $changed, $args ) = _added(@given);
        ok( !$changed, "$label: reports no change" );
        is_deeply( $args, \@given, "$label: args untouched" );
    }
};

subtest '_add_webapp_log_args caps the file when the caller did not' => sub {
    my ( $changed, $args ) = _added( "-v", "/x:/app", "node:22" );
    ok( $changed, "reports a change" );
    is_deeply(
        $args,
        [ "-v", "/x:/app", "--log-driver=k8s-file", "--log-opt=path=$LOG_DIR/app.log", "--log-opt=max-size=10m", "node:22" ],
        "a 10m cap is added, since the file counts against the account's quota"
    );

    ( undef, $args ) = _added( "--log-opt", "max-size=50m", "node:22" );
    is( scalar( grep { m/max-size/ } @{$args} ), 1, "a cap given in the split form is the caller's, and not doubled" );
};

subtest '_ensure_webapp_log_dir creates logs/ only when the args log into it' => sub {
    my $tmp     = File::Temp->newdir();
    my $log_dir = "$tmp/logs";

    ok( !ea_podman::util::_ensure_webapp_log_dir( "$tmp", ["--log-opt=path=/elsewhere/app.log"] ), "a log path elsewhere: nothing to do" );
    ok( !-e $log_dir,                                                                              "logs/ not created for a container that logs elsewhere" );

    ok( ea_podman::util::_ensure_webapp_log_dir( "$tmp", ["--log-opt=path=$log_dir/app.log"] ), "a log path inside: created" );
    ok( -d $log_dir,                                                                            "logs/ exists" );
    is( ( stat $log_dir )[2] & 07777, 0700, "logs/ is private to the account" );

    ok( !ea_podman::util::_ensure_webapp_log_dir( "$tmp", ["--log-opt=path=$log_dir/app.log"] ), "already there: nothing to do" );

    rmdir $log_dir;
    ok( ea_podman::util::_ensure_webapp_log_dir( "$tmp", [ "--log-opt", "path=$log_dir/app.log" ] ), "the split --log-opt form is recognised too" );
    ok( -d $log_dir,                                                                                 "and logs/ is created for it" );
};

# The rest drives _ensure_latest_container() the way
# SOURCES-util-webapp-port-binding.t does: every side-effecting dependency is
# stubbed except the registry and container dir (real, on temp paths).
sub _run {
    my (%args) = @_;

    my $container_root = $args{container_root};

    no warnings qw(once redefine);
    local $ea_podman::util::known_containers_file   = "$args{tmp}/registered-containers.json";
    local $ea_podman::util::webapp_dir_setup_script = "/bin/true";

    local *ea_podman::util::ensure_container_session           = sub { return 1 };
    local *ea_podman::util::_ensure_backup_conf_excludes_files = sub { return 1 };
    local *ea_podman::util::_get_container_root                = sub { return $container_root };
    local *ea_podman::util::generate_container_service         = sub { return 1 };
    local *ea_podman::util::reset_container_unit_failure       = sub { return 1 };
    local *ea_podman::util::sysctl                             = sub { return 1 };
    local *ea_podman::util::uninstall_container                = sub { return 1 };
    local *ea_podman::util::_get_new_ports                     = sub { return (44444) };
    local *ea_podman::util::_get_current_ports                 = sub { return (44444) };
    local *ea_podman::util::_podman_pull                       = sub { return 1 };
    local *ea_podman::util::_get_image_id                      = sub { return "sha-new" };
    local *ea_podman::util::_get_container_image_id            = sub { return "sha-old" };
    local *ea_podman::util::_get_container_image_ref           = sub { return };
    local *ea_podman::util::is_user_container_name_running     = sub { return 1 };
    local *ea_podman::util::_container_ports_all_loopback      = sub { return 0 };
    local *ea_podman::util::podman                             = sub { return 1 };

    my @creates;
    local *ea_podman::util::_podman_create_captured = sub {
        push @creates, [@_];
        return ( 1, "" );
    };

    ea_podman::util::register_container_as_root( $args{container_name}, "root", 0, "image:1", 1 ) if $args{pre_register_webapp};

    local $SIG{__WARN__} = sub { };    # the arbitrary-image warning is expected noise here
    local $@;
    eval { ea_podman::util::_ensure_latest_container( $args{container_name}, $args{opts}, @{ $args{start_args} || [] } ); 1 }
      or die "_ensure_latest_container died unexpectedly: $@\n";

    return $creates[0];
}

sub _log_args_of {
    my ($args) = @_;
    return [ grep { m/^--log-/ } @{$args} ];
}

SKIP: {
    skip "these tests seed the container registry directly, which requires root", 4 if $> != 0;

    subtest 'a --webapp-dir install logs into its own container dir' => sub {
        my $tmp    = File::Temp->newdir();
        my $root   = "$tmp/containers";
        my $staged = File::Temp->newdir();
        mkdir $root;

        my $create = _run(
            tmp            => $tmp,
            container_root => $root,
            container_name => "myapp.bob.01",
            opts           => { op => "install" },
            start_args     => [ "--webapp-dir=$staged", "--log-opt=max-size=10m", "--i-understand-the-risks-do-it-anyway", "node:22" ],
        );

        my $log_dir  = "$root/myapp.bob.01/logs";
        my $expected = [ "--log-opt=max-size=10m", "--log-driver=k8s-file", "--log-opt=path=$log_dir/app.log" ];

        is_deeply( _log_args_of($create), $expected, "podman create gets the container-dir log path" );

        my $conf = Cpanel::JSON::LoadFile("$root/myapp.bob.01/ea-podman.json");
        is_deeply( _log_args_of( $conf->{start_args} ), $expected, "the recorded start_args carry it, so upgrade and restore replay it" );
        is( $conf->{start_args}[-1], "node:22", "the image is still the last recorded arg" );

        ok( -d $log_dir, "logs/ exists before the container first starts" );
    };

    subtest 'an install without --webapp-dir is left alone' => sub {
        my $tmp  = File::Temp->newdir();
        my $root = "$tmp/containers";
        mkdir $root;

        my $create = _run(
            tmp            => $tmp,
            container_root => $root,
            container_name => "plain.bob.01",
            opts           => { op => "install" },
            start_args     => [ "--i-understand-the-risks-do-it-anyway", "redis:7" ],
        );

        is_deeply( _log_args_of($create), [], "no log flags are added to an ordinary container" );
        ok( !-e "$root/plain.bob.01/logs", "and no logs/ dir is made" );
    };

    subtest 'an install that names its own log path keeps it' => sub {
        my $tmp    = File::Temp->newdir();
        my $root   = "$tmp/containers";
        my $staged = File::Temp->newdir();
        mkdir $root;

        my @own    = ( "--log-driver=k8s-file", "--log-opt=path=$tmp/legacy/app.log" );
        my $create = _run(
            tmp            => $tmp,
            container_root => $root,
            container_name => "old.bob.01",
            opts           => { op => "install" },
            start_args     => [ "--webapp-dir=$staged", @own, "--i-understand-the-risks-do-it-anyway", "node:22" ],
        );

        is_deeply( _log_args_of($create), \@own, "an older plugin's log flags pass through untouched" );
        ok( !-e "$root/old.bob.01/logs", "no logs/ dir is made for a container that logs elsewhere" );
    };

    subtest 'an upgrade remakes a missing logs/ dir' => sub {
        my $tmp  = File::Temp->newdir();
        my $root = "$tmp/containers";
        my $dir  = "$root/myapp.bob.01";
        Path::Tiny::path($dir)->mkpath;

        my $conf = { ports => [], start_args => [ "--log-driver=k8s-file", "--log-opt=path=$dir/logs/app.log", "node:22" ] };
        Path::Tiny::path("$dir/ea-podman.json")->spew( Cpanel::JSON::pretty_canonical_dump($conf) );

        my $create = _run(
            tmp                 => $tmp,
            container_root      => $root,
            container_name      => "myapp.bob.01",
            opts                => { op => "upgrade", force => 1 },
            pre_register_webapp => 1,
        );

        is_deeply( _log_args_of($create), [ "--log-driver=k8s-file", "--log-opt=path=$dir/logs/app.log" ], "the recorded log path is replayed as-is" );
        ok( -d "$dir/logs", "logs/ is back before the recreated container starts" );
    };
}

done_testing();
