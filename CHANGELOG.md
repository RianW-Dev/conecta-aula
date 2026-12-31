# Registro de alterações — Conecta Aula

## Dezembro de 2026 — evolução do MVP

### Produto e experiência
- Reformulação da identidade visual e das páginas institucionais.
- Nova página “Sobre” e página “Como funciona” organizada em três jornadas: alunos, professores e instituições.
- Criação do Conecta Gestão para contas institucionais, oportunidades e acompanhamento de candidaturas.
- Área “Minhas candidaturas” para professores.
- Página institucional com apresentação do piloto e dos planos em validação.

### Segurança e manutenção
- Remoção do banco SQLite versionado da branch de desenvolvimento.
- Remoção do vínculo automático entre contas e perfis profissionais baseado apenas no nome.
- Correção da ordem dos decorators de autenticação em rotas de professores.
- Validação de redirecionamentos internos após login.
- CSRF no formulário de contato e remoção de renderização HTML insegura nas mensagens administrativas.
- Currículos movidos para armazenamento privado, com rota de download que verifica a autorização.
- Aplicações exigem oportunidade aberta e instituição ativa e verificada.
- Exclusões de professores limpam candidaturas, vínculos e avaliações relacionados.
- Migrações de campos de professores compatíveis com SQLite e PostgreSQL.
- Rate limiting em cadastro, login e formulários sensíveis.
- Recuperação automática de senha administrativa desativada até existir entrega de e-mail confiável.
- Senhas novas exigem pelo menos 12 caracteres.
- Cabeçalhos de segurança HTTP e rotação de sessão após autenticação.
- Validação de assinatura de arquivos de foto de perfil, com aceitação apenas de PNG/JPEG.
- Atualização de dependências e inclusão de `pip-audit` no CI.

### Validação automatizada
- GitHub Actions executa a suíte de testes no Python 3.11 e 3.14.
- O workflow executa também auditoria de vulnerabilidades conhecidas nas dependências.

## Observações

- O MVP ainda não oferece pagamentos, checkout, assinatura automática ou recuperação automática de senha por e-mail.
- Remover um arquivo da branch atual não o remove de branches ou do histórico Git. O banco SQLite ainda precisa de tratamento separado na branch principal e no histórico público.
- A aprovação administrativa de perfis e a verificação institucional são controles internos do MVP; não equivalem a certificação profissional ou garantia de contratação.
