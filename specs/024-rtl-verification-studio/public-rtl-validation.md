# Validação com RTL público — anexo M3a

**Recomendação: PULP APB GPIO primeiro; PULP APB UART depois.** São candidatos concretos para validar o caminho firmware no Cortex-M55 → MMIO → RTL real → interrupção → firmware. O GPIO é um primeiro alvo pequeno e sem dependências RTL declaradas; o UART amplia a validação para comunicação serial, FIFOs e esperas no barramento. O X-Verse Studio deve executar e apresentar esses testes pelo mesmo fluxo integrado previsto para a referência.

**Estado em 2026-11-27: inspeção de fontes concluída; compilação, integração, firmware e validação no Studio: `NOT_RUN`.** Os repositórios abertos permitem avançar sem esperar pelo IP privado do usuário. A inspeção não demonstra compatibilidade da ponte nem substitui a execução dos testes.

Este anexo define a direção de **M3a**, posterior à referência de **M0–M2** e anterior à admissão do IP/HAL do usuário em **M3b**. Ele não amplia a allowlist de implementação de M0–M2, não altera o contrato restrito `m55-apb3-reference-v1` e não declara M3a pronto para implementação. Antes de integrar cada alvo, fechar e revisar seu contrato de barramento, reset, IRQ, estímulos, firmware, observações e fontes; adicionar a allowlist exata e os testes correspondentes ao plano canônico. Nenhum IP público foi adicionado ao produto.

O objetivo é obter evidência funcional do caminho de integração. Os resultados futuros não estabelecerão equivalência geral ao Palladium, capacidade de SoC completo, temporização do RTL do Cortex-M55 ou compatibilidade com IPs arbitrários. O periférico pode ter sido desenvolvido para um sistema RISC-V: o contrato de MMIO e interrupções é que deve ser integrado ao modelo Cortex-M55, com firmware compilado para esse alvo.

## Sequência de admissão

| Etapa | Alvo | O que acrescenta | Estado |
| --- | --- | --- | --- |
| M0–M2 | Referência aritmética existente | Base controlada de firmware, RTL, IRQ, captura e Studio; escopo definido pelo design canônico | A referência independente tem evidência própria; a integração Studio permanece planejada |
| M3a.1 | PULP APB GPIO | Reset ativo baixo, leitura condicionada à fase APB, sincronização de entradas, pulso de IRQ e leitura com efeito colateral | NOT_RUN |
| M3a.2 | PULP APB UART atual | Endereçamento de registradores, handshake com espera, serial, FIFO, causas de IRQ e erros | NOT_RUN |
| M3b | IP/HAL do usuário | Contrato e casos específicos do SoC; comparação funcional com evidência externa quando disponível | Depende do pacote do alvo e de nova admissão |

O Cortex-M55 continua sendo o processador do firmware nessas propostas. Substituir o núcleo por um RISC-V de demonstração não verificaria o mesmo caminho pretendido pelo usuário.

## Immutable source inventory

Pins below were checked using the official repositories' commit APIs, not inferred from mutable default branches.

| Repository / inspected ref | Full commit | License observed |
| --- | --- | --- |
| pulp-platform/apb_gpio, master | f82caeb7f7d89427f05e9af5ed31e0675efe0d83 | Solderpad Hardware License 0.51 (SHL-0.51), LICENSE and source header |
| pulp-platform/apb_uart, main | 8182a85d234417db46fe833533f8536644d3bee3 | SHL-0.51, LICENSE and SPDX headers |
| pulp-platform/apb, v0.2.4 | 77ddf073f194d44b9119949d2421be59789e69ae | SHL-0.51, LICENSE |
| pulp-platform/obi, v0.1.7 | 0155fc34e900c7c884e081c0a1114a247937ff69 | SHL-0.51, LICENSE |
| pulp-platform/obi_peripherals, v0.1.1 | 079894a6cbd4e544c477643d184a4c340bd4e391 | SHL-0.51, LICENSE and UART SPDX headers |
| pulp-platform/register_interface, v0.3.6 | 9fc63015615acb11111e4bc3e858381e3e72405d | SHL-0.51, LICENSE; vendored files require their own notice inventory |
| pulp-platform/common_cells, v1.38.0 | 9afda9abb565971649c2aa0985639c096f351171 | SHL-0.51, LICENSE |
| pulp-platform/common_verification, v0.2.3 | 9c07fa860593b2caabd9b5681740c25fac04b878 | SHL-0.51, LICENSE |
| pulp-platform/axi, v0.35.1 | 43a1283b126c6f05afdf07ae5480f14e0e332687 | SHL-0.51, LICENSE |
| pulp-platform/tech_cells_generic, v0.2.11 | a9cae21902e75b1434328ecf36f85327ba5717de | SHL-0.51, LICENSE |

These dependency tags are inspected reference versions, **not a generated Bender lockfile or a proven mutually compatible resolved dependency set**. A build must freeze its actual source list, pins, target selections, and notices.

## Candidate 1 — APB GPIO

Primary files:

- [rtl/apb_gpio.sv](https://github.com/pulp-platform/apb_gpio/blob/f82caeb7f7d89427f05e9af5ed31e0675efe0d83/rtl/apb_gpio.sv)
- [Bender.yml](https://github.com/pulp-platform/apb_gpio/blob/f82caeb7f7d89427f05e9af5ed31e0675efe0d83/Bender.yml)
- [LICENSE](https://github.com/pulp-platform/apb_gpio/blob/f82caeb7f7d89427f05e9af5ed31e0675efe0d83/LICENSE)
- docs/APB_GPIO_reference.md is very short; RTL is the source for detailed behavior.

Interface and behavior identified by source inspection (execution NOT_RUN):

- Module `apb_gpio`; defaults `APB_ADDR_WIDTH=12`, `PAD_NUM=32`, `NBIT_PADCFG=4`. Retain these defaults initially.
- Scalar **APB3-style interface**, not an APB4 port: PADDR, PWDATA[31:0], PWRITE, PSEL, PENABLE, PRDATA[31:0], PREADY, PSLVERR. **No PSTRB or PPROT ports.** Do not generalize the modern UART's APB4 struct interface to this older GPIO.
- HCLK and asynchronous active-low HRESETn. dft_cg_enable_i is declared but not used in this source.
- PREADY is tied high; PSLVERR tied low. Reserved reads return zero and unmatched writes do nothing; this IP cannot test bus error delivery or waits.
- Only PADDR[6:2] is decoded, so higher address bits alias. The integration must define/restrict its region rather than imply complete 4 KiB address decode.
- External signals: gpio_in, gpio_in_sync, gpio_out, gpio_dir, gpio_padcfg, interrupt.
- Input sampling uses sync0, sync1, then the register returned by PADIN; sampling is enabled per group of four pins when any GPIOEN bit in that group is set. Delay stimulus assertions until the pipeline settles.
- Low bank register offsets: PADDIR 0x00; GPIOEN 0x04; PADIN 0x08; PADOUT 0x0c; PADOUTSET 0x10; PADOUTCLR 0x14; INTEN 0x18; INTTYPE for pins0–15 0x1c and16–31 0x20; INTSTATUS 0x24; pad config0x28–0x34.
- INTTYPE: 00 falling, 01 rising, 10 either edge; 11 has no implemented trigger. Both INTEN and GPIOEN gate detection.
- **interrupt is an event pulse** (`interrupt = |s_is_int_all`), not the reduction of latched status.
- INTSTATUS separately latches events and is **read-to-clear**, not write-one-to-clear. A new event takes priority over clearing in the same cycle.
- The source has upper-bank decode for up to64 pins, while its short doc says up to32; default32 avoids making an unvalidated larger-configuration claim.
- Bender.yml lists only rtl/apb_gpio.sv, no dependencies; no external RTL module instantiations were found.

### Exact gaps against the current reference bridge

1. Reset inversion/configuration: reference wrapper exposes active-high reset; GPIO requires active-low.
2. Address shape: bridge has uint8_t PADDR storage and a256-byte aligned32-bit aperture. GPIO defaults to12-bit PADDR; wrapper must zero-extend/restrict addresses explicitly and decide policy for aliases.
3. **Combinational read sampling is a concrete source-level risk.** GPIO drives PRDATA only when PSEL && PENABLE && !PWRITE. Packaged Renode1.17 IntegrationLibrary APB3::read sets PENABLE=1 and, for already-high PREADY, samples *prdata before its next evaluate/tick. The existing arithmetic IP's ungated read data does not expose this. An adapter fix or explicit wrapper behavior must evaluate the access phase before sampling, without taking the clock edge that clears INTSTATUS. This is an inference from source, not a reproduced runtime failure.
4. IRQ stimulus and sampling must preserve a short pulse, with register read side effects tested independently of IRQ level.
5. All planned initial MMIO must use aligned32-bit accesses; byte/halfword operations remain outside the reference contract. GPIO itself provides no byte strobes.

Bridge source inspected locally: deps/renode_1.17.0-portable/plugins/IntegrationLibrary/src/buses/apb3.cpp; current wrapper examples/rtl-cosim/m55-apb3/sim/renode_adapter.cpp. No changes were made.

### Proposed finite tests (all NOT_RUN)

- Reset register values; write/read GPIOEN, direction, pad config.
- PADOUT write, SET, CLR with distinct masks; compare output pins and register reads.
- Fixed test wrapper stimulus or output-to-input loopback; account for synchronization and group enable.
- Rising, falling, both-edge selection; disabled-pin suppression.
- Firmware ISR captures INTSTATUS once; first read returns event, second read returns zero; count exactly one selected event.
- Burst-separated events, masked NVIC then unmask, and disconnected IRQ negative with bounded firmware timeout. A latched status observation must not be confused with successful interrupt transport.
- Reserved/address-alias policy, explicit rejection of unsupported access sizes; preserve reference behavior and test any adapter change against both reference and GPIO.

## Candidate 2 — modern APB UART

Primary files:

- [README.md](https://github.com/pulp-platform/apb_uart/blob/8182a85d234417db46fe833533f8536644d3bee3/README.md)
- [src/apb_uart.sv](https://github.com/pulp-platform/apb_uart/blob/8182a85d234417db46fe833533f8536644d3bee3/src/apb_uart.sv)
- [src/apb_uart_wrap.sv](https://github.com/pulp-platform/apb_uart/blob/8182a85d234417db46fe833533f8536644d3bee3/src/apb_uart_wrap.sv)
- [Bender.yml](https://github.com/pulp-platform/apb_uart/blob/8182a85d234417db46fe833533f8536644d3bee3/Bender.yml)
- [APB-to-OBI adapter](https://github.com/pulp-platform/obi/blob/0155fc34e900c7c884e081c0a1114a247937ff69/src/apb_to_obi.sv)
- [UART register block](https://github.com/pulp-platform/obi_peripherals/blob/079894a6cbd4e544c477643d184a4c340bd4e391/hw/obi_uart/obi_uart_register.sv)
- [UART interrupt block](https://github.com/pulp-platform/obi_peripherals/blob/079894a6cbd4e544c477643d184a4c340bd4e391/hw/obi_uart/obi_uart_interrupts.sv)

The current repository wraps **OBI UART**. It must not be described as the old archived apb_uart_sv implementation.

Interface and behavior identified by source inspection (execution NOT_RUN):

- apb_uart_wrap uses APB request/response structs including pstrb/pprot, instantiates apb_to_obi and obi_uart.
- The legacy scalar apb_uart front end exposes a **three-bit word-index PADDR**, converts it to byte address `{PADDR,2'b0}`, ties pstrb to all ones and pprot to zero. Feeding the reference byte address into this port unchanged would misaddress registers.
- Active-low RSTN/rst_ni; underlying OBI UART describes asynchronous reset.
- TX/RX serial pins plus modem CTS/DSR/DCD/RI inputs and RTS/DTR/OUT1/OUT2 outputs; assign explicit initial/tie-off values.
- APB-to-OBI forwards write strobes to OBI byte enables (all ones on reads), PRDATA and OBI err to PSLVERR. Its address/response FSM drives PREADY only on the response phase and OBI rvalid; **not constant-ready**. It asserts that PENABLE is present during response.
- UART register block grants requests and registers response-valid. This handshake must be qualified with the current bridge; no wait-state compatibility has been claimed.
- Registers are8-bit values, four-byte aligned; only write byte-enable0 permits a write and only low8 bits are used. Initial32-bit accesses can be chosen deliberately, but this does not validate general byte-lane behavior.
- Decode uses three register-index bits after the alignment shift. DLAB multiplexes divisor latch and data/IER registers.
- Register paths can raise error for unsupported accesses; reference bridge does not surface PSLVERR as a qualified bus fault, so error handling is an explicit gap.
- IRQ is active high and remains high while a registered interrupt condition is present; unlike GPIO it is not merely an event pulse. Clearing is cause-specific (data/status/ISR handling), not a universal W1C.
- Underlying sources implement FIFO, parity/framing/overrun status and RX timeout logic. Presence of code is not a correctness claim.

### Dependency/source closure

Direct manifest: apb0.2.4, obi0.1.7, obi_peripherals0.1.1, register_interface0.3.6. Register-interface path is a separate wrapper and need not be included in a carefully reviewed minimal APB elaboration, but the package manifest declares it.

The eight OBI UART files are hw/obi_uart/obi_uart_pkg.sv, obi_uart_baudgen.sv, obi_uart_interrupts.sv, obi_uart_modem.sv, obi_uart_rx.sv, obi_uart_tx.sv, obi_uart_register.sv, obi_uart.sv. Required common-cell usage includes fifo_v3, sync, and registers/assertions headers. APB and OBI typedef headers plus obi_pkg and apb_to_obi are also needed.

Inspected manifest graph:
- apb → common_cells1.16.2.
- obi → common_cells1.38.0, common_verification0.2.3.
- obi_peripherals → common_cells1.37.0, obi0.1.3.
- register_interface → axi0.35.1, common_cells1.21.0; also has a vendored lowRISC import declaration pinned to47a0f4798febd9e53dd131ef8c8c2b0255d8c139.
- axi → common_cells1.21.0, common_verification0.2.0.
- common_cells1.38.0 → common_verification0.2.0, tech_cells_generic0.2.11.
- tech_cells_generic0.2.11 → common_verification0.2.0.
- common_verification0.2.3 has no declared dependencies.

This identifies the package graph, not a tested resolver result. The immutable table pins the inspected top/direct and representative transitive versions. Freeze the eventual resolver output or an explicit minimal source list; retain per-file licenses and vendored notices. Do not report “four dependencies only.”

### Proposed finite tests (all NOT_RUN)

- Reset values and DLAB register multiplexing; read/write divisor.
- Program a fixed small divisor and8N1 framing; polling TX to RX loopback for a short known byte sequence with bounded timeouts.
- RX interrupt path and clearing after draining data; confirm no repeated/stuck IRQ after service.
- TX-empty interrupt cause and clearing semantics.
- FIFO enable/reset/trigger thresholds, separately controlled RX injection for overrun and parity/framing faults.
- Masked/disconnected IRQ negatives; bus-handshake assertions and error propagation before claiming those capabilities.

## Other candidates / boundaries

Antmicro's official Renode-Verilator examples are useful wrapper/build references. OpenTitan UART uses TL-UL and a broader generated-package/primitive closure, so it is a later adapter task. LiteX peripherals are useful generated-RTL candidates once generator version, generated artifact identity, and selected bus are frozen. None is a drop-in or already-qualified claim for this bounded APB3 reference. Primary links: [Renode–Verilator integration](https://github.com/antmicro/renode-verilator-integration), [OpenTitan UART interfaces](https://opentitan.org/book/hw/ip/uart/doc/interfaces.html), [OpenTitan UART test plan](https://opentitan.org/book/hw/ip/uart/data/uart_testplan.html), and [LiteX](https://github.com/enjoy-digital/litex).


## Contrato de entrada para cada IP público

Esta lista é o conteúdo mínimo da futura emenda de M3a; não é uma autorização implícita para arquivos fora da allowlist atual.

1. **Identidade e fontes.** Fixar commit completo de cada repositório, lista ordenada dos arquivos realmente elaborados, parâmetros, includes, geradores, hashes, licenças e avisos aplicáveis. Registrar separadamente wrapper próprio e RTL upstream. Resolver e fixar dependências antes de chamar o pacote de reproduzível; a tabela acima não é um lockfile produzido pelo Bender.
2. **Contrato elétrico e de barramento.** Fixar módulo top, largura/unidade do endereço, região mapeada, tamanho/alinhamento dos acessos, byte lanes, comportamento de PREADY/PSLVERR, clock e reset. Qualificar a avaliação combinacional e a ordem das bordas da ponte. Uma limitação de erro ou espera deve bloquear os testes que dependem dela, sem tornar esses casos PASS.
3. **Estímulos e IRQ.** Fixar polaridade, largura e fonte dos pulsos/níveis, linha NVIC, sinais externos e valores iniciais. Estímulos devem ser determinísticos e pertencentes ao wrapper/testbench revisado; nenhum comando ou código arbitrário vindo do navegador é admitido. A ação de mascarar a NVIC não prova que a ponte transporta um pulso: verificar separadamente status do IP, transporte do evento e entrada na ISR.
4. **Firmware e oráculo.** Definir ELF, startup, mapa de memória, HAL de teste, limites de espera e assinaturas positivas/negativas de cada caso. Manter `firmwareVerdict` separado de `caseAssessment`: um teste negativo esperado pode passar enquanto o firmware registra a falha esperada. Não reutilizar as constantes do IP aritmético para um alvo novo.
5. **Observações sem efeitos ocultos.** INTSTATUS do GPIO é read-to-clear. A ISR deve guardar o valor lido uma vez em um mailbox de RAM; leituras adicionais de diagnóstico não podem apagar o evento antes do firmware. Definir quais leituras são observacionais, quais têm efeitos colaterais e quando ocorrem. O coletor do Studio deve usar os registros de RAM produzidos pelo teste para o veredito, e não inserir leituras extras do status do periférico no meio do cenário.
6. **Arquivos, revisão e evidência.** Publicar a lista exata dos novos arquivos/modificações, vincular tarefas e casos, revisar o contrato antes da implementação e conservar a evidência da referência. Uma correção da ponte deve ser verificada tanto na referência quanto no novo IP. A aceitação refere-se ao par exato de revisões da plataforma e do Studio e aos hashes dos artefatos executados.

## Fluxo futuro obrigatório no X-Verse Studio

Reutilizar as fronteiras públicas de XDL, Maestro e Argus previstas pelo design canônico. A admissão de um GPIO ou UART será um novo contrato nomeado; a interface não deve liberar o alvo por simples troca de ELF ou biblioteca no contrato da referência.

| Ação no Studio | Comportamento esperado | Evidência necessária |
| --- | --- | --- |
| Selecionar alvo público admitido | Mostrar GPIO/UART, contrato, revisão upstream, wrapper, firmware e artefatos imutáveis | Identidades do snapshot e do pacote; origem upstream separada do wrapper |
| Configurar cenário | Oferecer somente parâmetros e casos que o contrato admite; explicar entradas, loopback e IRQ selecionados | XDL canônico e configuração funcional efetiva |
| Executar preflight | Conferir perfil, artefatos, ferramentas, capacidade e compatibilidade antes de iniciar | Diagnóstico exato de pronto/bloqueado; importação isolada não é prontidão |
| Iniciar caso | Browser → backend → Maestro → Renode com RTL real; novo run ID e propriedade original do processo | Captura nativa, eventos de lifecycle e identificação do caso, sem observações sintéticas |
| Inspecionar resultado | Mostrar separadamente firmware, avaliação do caso, execução, cleanup e integridade; apresentar o mailbox sem leitura colateral do IP | Observações brutas e assinatura esperada, relógios declarados e limitações |
| Inspecionar waveform opcional | Expor somente sinais/limites admitidos e cobertura real | Artefato com hash, domínio e origem do clock, último tick e truncamento explícito |
| Parar ou cancelar | Usar o fluxo público de ownership/cleanup, inclusive antes da prontidão e durante um teste bloqueado | Latência e resultado de cleanup medidos; nenhuma liberação presumida |
| Reabrir e repetir | Ler histórico preservado sem executar; rerun cria nova execução e repete a admissão atual | Fontes originais, nova identidade de execução e associação explícita entre rodadas |

O painel deve distinguir **RTL upstream**, **wrapper de integração**, **firmware de teste** e **resultado observado**. A presença de um card ou screenshot não comprova a integração: a aceitação exige execução pelo navegador contra o backend real e os artefatos nativos identificados.

## Casos candidatos de aceitação M3a

Os IDs abaixo são candidatos locais deste anexo. Todos estão **PLANNED / NOT_RUN**; devem ser integrados à rastreabilidade canônica quando a emenda de M3a for revisada. Nenhum substitui RV-AC01–RV-AC24 ou afirma sua conclusão.

| ID | Caso e condição de aceitação futura | Escopo |
| --- | --- | --- |
| M3A-G01 | Compilar a fonte GPIO fixada com wrapper explícito; reset e mapa de registradores correspondem à fonte; pacote conserva hashes e licenças | RTL e pacote |
| M3A-G02 | Leitura APB obtém PRDATA válido na fase de acesso; primeiro INTSTATUS retorna o evento pré-clear e segundo retorna zero, sem apagamento prematuro | Ponte e RTL |
| M3A-G03 | HAL configura direção/GPIOEN; PADOUT, SET e CLR produzem valores observados nos pinos; loopback respeita o atraso de sincronização | Firmware e RTL |
| M3A-G04 | Estímulo de borda selecionado gera pulso transportado à NVIC; ISR guarda a causa em RAM; bordas e pinos desabilitados não geram contagens extras | IRQ e firmware |
| M3A-G05 | IRQ desconectada produz timeout e assinatura negativa prevista, conservando o fato de o evento existir no IP; avaliação esperada não esconde a falha do firmware | Controle negativo |
| M3A-U01 | Fechar fontes/dependências do UART; comprovar conversão byte-address/word-index e DLAB; byte lanes e erros têm política explícita | Pacote e barramento |
| M3A-U02 | APB com PREADY variável completa as transações sem perda ou duplicação; assertions de handshake passam; comportamento de erro é verificado antes de ser anunciado | Ponte e RTL |
| M3A-U03 | HAL configura divisor e 8N1; sequência curta e conhecida faz TX→RX em loopback, inicialmente com polling e limites de espera | Serial e firmware |
| M3A-U04 | RX IRQ conduz à ISR; drenagem dos dados limpa a causa correta; TX-empty/FIFO têm casos separados, sem IRQ presa ou repetida indevidamente | Interrupções e FIFO |
| M3A-U05 | Casos de erro de serial e IRQ desconectada produzem exatamente as assinaturas previstas; capabilities ausentes ficam bloqueadas | Controles negativos |
| M3A-S01 | Usuário cria/seleciona cada alvo no Studio, executa preflight e casos positivos/negativos e vê os mesmos IDs/valores das fontes Argus verificadas | Fluxo completo de UI |
| M3A-S02 | Cancelamento, perda de prontidão, integridade alterada e cleanup desconhecido permanecem visíveis e nunca se tornam PASS geral | Falhas e ownership |
| M3A-S03 | Resultado histórico continua legível após remover a ferramenta; rerun cria novo ID, revalida os bytes e preserva as evidências anteriores | Readback e rerun |
| M3A-R01 | Toda alteração da ponte repete os casos afetados da referência aritmética e do alvo público; falha de um alvo não é compensada pelo PASS do outro | Regressão |

Evidência futura deve incluir comandos reais, revisões, versões das ferramentas, hashes, configuração, tempos limite, códigos de saída, capturas e revisão do candidato. Ausência, skip, mock, teste ainda planejado ou fonte apenas inspecionada mantém o caso NOT_RUN. A comparação com Palladium só pode usar observações e identidades explicitamente fornecidas; relógios distintos não permitem inferir equivalência de ciclos.

## Próximo passo de engenharia

Após fechar M0–M2, preparar a emenda **M3a.1 GPIO** a partir dos fatos acima, começando pela amostragem APB e pelo transporte do pulso de IRQ. Recomendação de modelo: **Astra com raciocínio alto** para revisar o contrato de barramento/IRQ; **Sol com raciocínio alto** para a implementação delimitada e seus testes; **Terra** para conferir interação e apresentação no Studio após existir evidência funcional. Essa escolha é julgamento de adequação à tarefa, sem alegação de benchmark, preço ou troca de modelo.
