# Public E-38 reference firmware verification

## Finding

The E-01 admission and IT-06 debugger tests pinned the entire historical local RTL reference ELF at SHA-256 `0945be9ea768b0b12e466097697bea590062af332de65270e45b0758a72f43ef`. The public E-38 workflow qualifies that firmware from clean source with the pinned ARM tools. The ELF includes absolute checkout and build paths in DWARF. Hosted run [49045374333](https://github.com/The-Xverse/xverse-studio/actions/runs/49045374333) failed both cases at the full-file hash assertion. The job archive SHA-256 is `e19b08a9396dee2c30e6f414776f0564fbe0187cae25677226268b5ad5197b7a`.

A read-only comparison of the historical ELF and two public-source local rebuilds found an identical entry point (`0x5d`) and one identical executable load at physical and virtual address zero. Its 632 file bytes have SHA-256 `820e0b1f0924d23892425c69f77162fa227d71704035259b76a32e21a1cafc2f`. The comparison of the historical ELF and the exact local rebuild from platform `229988d625c699c92bb3cf41bfcb6146c3c9015a` found differing bytes only in four DWARF sections. Those sections are `.debug_info`, `.debug_macro`, `.debug_line`, and `.debug_str`.

## Verification allocation

For public E-38, verify the full `firmware.elf` size and SHA-256 against its qualified reference bundle manifest. Bind that manifest and firmware digest to the corresponding build entry in the trust candidate and verify the source revisions agree. Check the ELF32 little-endian entry point and the exact historical executable load, including its address, flags, size and SHA-256. This retains the accepted program bytes while recording a separate identity for each complete rebuilt ELF. The historical full-ELF SHA remains the identity of the historical evidence.

E-01 continues to require the existing admission, ELF identity, vector, ABI, immutable store and inbox outcomes. IT-06 continues to require digest agreement after staging and the existing live GDB/MI attach, reset-vector PC and mailbox observations. The change is limited to the already admitted Studio paths `tests/dx_native.py`, `tests/contract/test_dx_elf_admission.py` and `tests/contract/test_dx_ide_templates.py`. It affects DX-T004, DX-T007, DX-T010 and DX-T011 evidence and introduces no widening of runtime admission or hardware support. Existing REF-002 dispositions and release limitations carry forward.

Verify both cases with the fresh qualified bundle and the retained historical fixture. A changed complete ELF must fail its manifest or trust binding. A different executable load must fail even with self-consistent full-file identities. The exact public candidate must still complete the accepted Linux roster under the recorded A2-K5 exception.
