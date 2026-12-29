# Documentação do Conecta Aula

Use estes documentos como referência para a branch atual:

- **[README.md](README.md)** — visão geral, funcionalidades e execução local.
- **[DEPLOY.md](DEPLOY.md)** — variáveis de ambiente, banco de dados, armazenamento privado e preparação para produção.
- **[CHANGELOG.md](CHANGELOG.md)** — principais alterações do projeto.

## Código

- `app.py` — rotas, autenticação, regras de negócio e modelos.
- `templates/` — páginas HTML renderizadas pelo Flask.
- `static/css/` — estilos da aplicação e do Conecta Gestão.
- `tests/test_institutional_mvp.py` — testes automatizados dos fluxos e controles de segurança.
- `.github/workflows/conecta-gestao.yml` — testes e auditoria de dependências no CI.

## Estado do MVP

O projeto ainda está em desenvolvimento. Consulte a seção “Limites atuais do MVP” no README e o checklist de produção em DEPLOY.md antes de usar dados reais.
