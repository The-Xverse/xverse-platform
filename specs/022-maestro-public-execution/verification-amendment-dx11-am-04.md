# MPX-T04 and MPX-T08 owned readiness publication for retirement

The E-37b Linux count on platform
`faf16bacc691e2689e8a8e702dd22516a6544935` failed
`test_unknown_cleanup_cannot_be_retired` before attempting retirement.
It observed cleanup `released` where `unknown` was expected. The
fixture did not assert a running Start, and the original Start result
was not recorded. The amended Stop-during-launch case passed.

The read-only comparison on the original and E-37b revisions identified
an incomplete readiness file hazard. The owned fixture opened its final
readiness name before writing the JSON, and the parent read that name as
soon as it existed. A pinned child that writes the JSON in two parts with
a bounded pause reproduced the failing assertion, with cleanup beginning
before the writer completed. A distinct writer-open fault also reproduced
the assertion. The historical trigger remains unestablished. Ordinary
non-counted repeats passed on both revisions.

Publish the owned child's complete readiness JSON atomically in the
temporary fixture directory. Require the retirement test to attest a
running Start before setting the simulated unknown-cleanup flag. Preserve
the actual child, original evidence checks and failed retirement
assertions. Only `tests/maestro_public/test_runtime.py` and
`tests/maestro_public/test_recovery.py` are in implementation scope.
Platform execution code, runtime policy and recovery contracts retain
their existing behavior.

Verify the split-write reproduction before and after the amendment,
repeat the focused runtime and recovery suites, and count the full paired
successor. This traces MPX-FR-005 and MPX-FR-008 to AC-03/05/06 and
keeps the existing platform 025 REF-002 dispositions. Fixtures use the
same virtual, local test authority.
