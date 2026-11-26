# recredit-instagram

Publicação automática dos carrosséis do @recreditcond.

- Cada post é uma pasta em `posts/<data>-<nome>/` com as imagens `1.jpg`, `2.jpg`... (JPEG, 1080x1350) e um `post.json`.
- `status` no `post.json`: `agendado` (sai sozinho no `publishAt`), `manual` (publicado à mão, o robô ignora), `publicado`, `teste`.
- O GitHub Actions roda de hora em hora e publica o que estiver agendado e vencido.
- Segredos (em Settings > Secrets and variables > Actions): `IG_TOKEN`, `IG_USER_ID`, `IG_APP_ID`, `IG_APP_SECRET`. Nunca coloque valores deles no código.
- O token do Instagram vale 60 dias e precisa ser renovado antes de vencer.
