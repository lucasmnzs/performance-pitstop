# Como contribuir

Relatos e correções são bem-vindos, em português ou inglês.

- **Achou um erro ou usou no seu app?** Abra uma [issue](../../issues/new/choose). Tire antes senhas, chaves e dados de clientes.
- **Quer mudar um ajuste?** O texto de cada um fica em `skills/performance-pitstop/references/`. Mantenha as mesmas partes: por que dói, o que procurar, feito quando, não se aplica, meça, aplique e armadilhas. Afirmação sobre uma ferramenta vem com o link da documentação no pull request.
- **Quer mudar um script?** Eles usam só o que já vem no Python e no Node, de propósito. Inclua um teste e rode:

  ```bash
  python skills/performance-pitstop/scripts/test_pitstop.py
  ```

- **Quer mexer na pixel art?** Edite `docs/desenhar.py`, instale o Pillow (`pip install pillow`) e rode `python docs/desenhar.py`. Não edite os SVG à mão: eles são refeitos.

Um assunto por pull request, como no box: uma peça por vez.
