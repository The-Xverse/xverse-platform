# Comece aqui — EGM para implementar no Codex

Este pacote prepara uma capacidade do X-Verse para executar firmware Arm Cortex-M55 contra RTL, **com o X-Verse Studio na primeira entrega funcional**. Contém arquitetura, contratos, tarefas, aceitação e revisão EGM. A integração no Studio ainda é trabalho planejado.

## Estado da revisão e início da implementação

A revisão EGM está **CONVERGED**: duas rodadas completas e consecutivas, com revisores novos, não encontraram Blocker ou Major no mesmo conjunto de conteúdo. O histórico do primeiro ciclo e as correções do segundo permanecem preservados. A revisão aprova a prontidão do plano M0–M2; a implementação ainda não começou e os 24 casos de aceitação continuam NOT_RUN.

Confira [egm/review-status.md](egm/review-status.md), seus manifests e a correspondência dos hashes. Com o alvo inalterado, prossiga para M0 e depois M1/M2 conforme as dependências. Uma alteração de arquitetura ou contrato exige a revisão afetada do sucessor. Não reinicie a revisão já concluída apenas por abrir uma nova sessão. A aceitação do produto e a integração na main permanecem etapas posteriores.

## O que implementar

O fluxo será: escolher a referência M55/RTL no Studio, conferir firmware e modelo, executar preflight, iniciar o teste real através do Maestro e consultar resultados, IRQ, entradas congeladas e evidências. Renode executa o firmware; Verilator executa o modelo compilado do RTL. O navegador não controla os ciclos do hardware.

A primeira versão usa a referência APB3 fornecida. O caso normal deve passar. O caso com IRQ deliberadamente desconectada deve mostrar a falha esperada, preservando o FAIL do firmware. A compilação permanece no comando nativo fixo; o Studio recebe artefatos identificados e mostra o recibo.

O próprio IP/HAL entra depois de fornecer o contrato real. A seleção de IPs públicos para a etapa intermediária está em [public-rtl-validation.md](public-rtl-validation.md); sua existência não é prova de compatibilidade com a ponte atual.

## Ordem de leitura

1. AGENTS.md de ambos os repositórios e instruções locais efetivamente presentes.
2. [design_draft.md](design_draft.md): requisitos e arquitetura canônicos.
3. [sources.md](sources.md) e [baseline-inventory.json](baseline-inventory.json): versões e pontos de integração existentes.
4. Todo o diretório [contracts](contracts/): runtime/evidências, perfil, captura, proveniência, pacote XDL exato, confiança do host, enrollment-authoring/enrollment.schema, import-result e comparison-result com seus schemas, argus-protocol-probe, verification-receipt com schema/exemplo, installation-identity.md e installation-identity-examples.json, qualification-identities.md e qualification-identity-examples.json, build-receipt.md/build-receipt.schema.json/build-receipt-examples.json, rtl-source-identity.md/rtl-source-identity-examples.json, generated-script-identity-examples.json e seleção Linux com exclusões. Leia também os recursos e ledgers referenciados pelos contratos.
5. [implementation-files.json](implementation-files.json), [tasks.md](tasks.md), [acceptance.md](acceptance.md) e [traceability.json](traceability.json).
6. [egm/review-status.md](egm/review-status.md): resultado efetivo da revisão e pendências.
7. A alocação complementar em xverse-studio/specs/002-hardware-verification-workbench.
8. [CODEX_PROMPT.md](CODEX_PROMPT.md): instrução para a sessão de implementação.

Os documentos técnicos estão em inglês para acompanhar os repositórios; este início e o prompt estão em português.

## Bases e branches

| Repositório | Base selecionada | Pacote |
| --- | --- | --- |
| xverse-platform | 7e6f91e385f836f0f0e944b8c830aee930f5c771 | specs/024-rtl-verification-studio |
| xverse-studio | 00569aaef5bf5a52de5199cd6ffa947656af7989 | specs/002-hardware-verification-workbench |

O Studio atual já fixa esse SDK. A seleção das bases não aceita automaticamente seus marcos históricos. Ambos os planos usam a branch local plan/egm-m55-rtl-studio-20261127. Crie branches de implementação separadas a partir dos commits completos dos planos.

A prova standalone está em feature/022-m55-rtl-cosim: fonte executada 70ca421; documentação/evidência da919e7. O SDK novo já tem outro recurso 022. Portanto, porte somente os arquivos previstos, preservando a origem e usando 024; não faça cherry-pick cego do diretório antigo 022.

## Marcos e limites

- **M0:** reconciliar versões, portar a referência, conferir build/hashes e validar captura direta do Renode sem listener ou subprocesso Robot.
- **M1:** fluxo real completo no Studio, casos positivo/negativo, cancelamento, Maestro, duas fontes Argus e resultados. Uma CLI isolada não fecha este marco.
- **M2:** VCD limitado, download, histórico, nova execução e comparação funcional de evidências externas.
- **M3a — etapa pública:** avaliar/admitir GPIO e UART abertos conforme o anexo; exige contrato específico e seus próprios testes.
- **M3b:** primeiro IP/HAL do usuário, condicionado aos seus dados reais.

O contrato usa somente fatos públicos disponíveis: o código de saída do processo fica explicitamente indisponível; a captura é guardada antes da parada coordenada. O host escolhe um registro independente de confiança para cada build admitido. Os 128 claims persistentes do serviço são um limite separado de uma execução ativa.

A referência standalone já executou os testes descritos na evidência. Ela não executou no Studio, com o seu IP/HAL ou no Palladium. A captura direta proposta também precisa da prova M0. Revisão EGM avalia o plano; não é teste do produto.

A lane Windows continua congelada pelo ADR-0069. Este pedido não remove o congelamento. O primeiro provedor é Linux x86_64; requisitos e resultados anteriores de Studio 001/Autoverse permanecem preservados.

A integração GitHub recusou a criação remota com HTTP 403, Resource not accessible by integration. As branches são locais e importáveis pelos bundles/patches; não houve publicação nem merge. Veja as instruções do LEIA-ME no pacote portátil.

## Próxima ação

Abra os dois repositórios no Codex, importe as branches quando necessário e forneça CODEX_PROMPT.md. A sessão confere os hashes do alvo revisado e inicia M0–M2 nas dependências registradas. Recomendo Astra/high para reconciliação e revisão de arquitetura/lifecycle; Sol/high para tarefas delimitadas; Terra para revisão visual após prova funcional. São recomendações por tarefa, sem alegação de preço, benchmark ou troca automática.

O primeiro projeto mantém os tokens de artefatos sem resolução até **Apply enrolled build**. A seleção vem do inventário do host; recibo/proveniência podem ser consultados antes de existir execução. O salvamento usa PUT de Deployment e depois Scenario, encadeando revisões, sem promessa de transação entre documentos. Uma atualização incompleta exige reload/reconciliação. O teste de protocolo Argus é evidência sintética de armazenamento, não fecha AC12.

A qualificação nativa prevista usa run.py qualify com --trace-mode none ou vcd; package recebe --verification-receipt explicitamente. O objeto completo fica embutido em build-receipt.json.verification, e seu hash canônico precisa corresponder ao registro independente de confiança. A prova deve pertencer ao source/build atual; o sucesso standalone antigo ou result.json não a substitui. O pacote continua com oito membros fixos; Studio M1 não é pré-requisito dessa qualificação M0.

A identidade estável do provedor é definida em installation-identity.md e permanece distinta do domínio de identidade da qualificação nativa definido em qualification-identities.md. O contrato fechado do recibo de build, build-receipt.md, incorpora a prova verificada sem criar dependência circular. O escopo continua com **95 caminhos de produção permitidos (84 + 9 da emenda A-002 + 1 da emenda A-006 + 1 da emenda A-007) e 24 casos NOT_RUN**; Studio M1 é obrigatório, Windows permanece congelado e não houve publicação remota.
