# E-38 public successor checkpoint

## First assembled attempt

The platform successor at `2766f46da7bc8c3042b7fe81ad5b7523b57530da` assembled public platform `main` and the draft E-38 head. Studio `a2f80ce5b7407e731089a2ce5ba178e63a56d666` adds the full-history CI checkout and formal upgrade guidance to the pre-AEB release lineage. The public SDK remained at `e1d5e77e00614b332c0e488be00c1c697233c968`. A frozen Studio installation measured 264 formal implementation files and digest `sha256:1f9903ad095cb38ab70db3e400ee61a1e9fcdf6b481e3efe8a7d56537f4f069a`, equal to the existing public witness.

Platform returned 207 passes and 136 passing subtests, the HDK rebuild returned exit 0, and Studio returned seven passes including the formal-suite replay and both-launcher identity check. The host verdict was **void**. Four samples exceeded the recorded 1-minute load limit during the attempt, which overlapped a disk audit. The test exits are diagnostic evidence only. Both cleanup checks found zero surviving temporaries.

| Record | SHA-256 |
| --- | --- |
| Host verdict | `7e1ee5f7136ffe4a3798b00e4064cfeccb9a8e1633ea4737c5fb885b9a9e6816` |
| Platform JUnit | `12ea6814987449ee200e1645359ed048182314db8be09c847ec24b4f86c9e7ae` |
| Studio JUnit | `7ad5a8a485b2943dc22718c6c4e8a868185b2f981dde744507767d618ef08cfd` |

## Shared Studio failures

A local replay of the nine failed tests shared by the public #22 and #23 hosted runs produced nine failures. Every test matched its [024 A-002 signature](../../../024-rtl-verification-studio/egm/amendments/A-002/failure-signatures.json) exactly by case ID, assertion type, normalized first message and source location. The replay used the original public Studio head `b4ce1fbb74ebbe003ecba1f61d271d69caea0121` and frozen SDK installation. Replay JUnit SHA-256 is `cde26e441a6308a8008bf413976db25b18d346211bf6e6981e8a271cecf81f07`. This locates the failures in the 024 baseline and preserves the E-38 release exception for A2-K5. The public acceptance decision still needs to address the hosted results for the exact release and its prerequisites.

## Verification provisioning

The test-owned Linux fixture build uses the public 024 SDK checkout as the source for native RTL qualification. It packages the trace-off qualification before generating the VCD qualification used by the platform trace cases. The E-38 checkout builds HDK 1.1.0 from the packaged bundle and its qualification trust candidate. Studio consumes the resulting fixture paths and keeps its installed SDK pin at 024. The scripts provide test inputs under an isolated runtime directory and leave production enrollment to the operator.

The host tool provisioning script verifies the Renode, Arm GNU Toolchain, CMake and Verilator archive hashes before extraction and selects the pinned Renode build helper revision. The offline X-COM admission inputs for the platform native exchange remain subject to the existing package lock. The hosted workflows and their runs must provide evidence beyond the local checkpoint before presentation for acceptance.
