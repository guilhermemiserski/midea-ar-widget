<div align="center">

<img src="product.png" alt="Widget do ar-condicionado" width="300">

# ❄️ Ar — widget desktop para ar-condicionado Midea

**Um controle remoto que mora no canto da tela: liga, desliga, muda modo, temperatura e ventilação do seu Midea pela rede local, sem abrir o celular.**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![pywebview](https://img.shields.io/badge/pywebview-UI_em_HTML-4B8BBE?style=flat-square)
![asyncio](https://img.shields.io/badge/asyncio-aiohttp-2C5BB4?style=flat-square)
![Windows](https://img.shields.io/badge/Windows-0078D6?style=flat-square&logo=windows&logoColor=white)
![PyInstaller](https://img.shields.io/badge/PyInstaller-.exe-FFD43B?style=flat-square)

</div>

---

## ✨ O que faz

- 🖥️ **Widget sempre visível**, sem moldura, cantos arredondados e ancorado no canto superior direito.
- 🔽 Visual **compacto** com o essencial e modo **expandido** com todos os controles.
- 🌡️ **Liga/desliga, modo** (auto, frio, desumidificar, calor, ventilar), **temperatura-alvo** e **velocidade** (silent → full).
- 🔁 Atalhos para **swing, eco, turbo e display**.
- ⏰ **Desligar às HH:MM**.
- 📡 Conversa **direto com o aparelho na LAN** (`midea-lan`); a nuvem só é usada uma vez, no login, para buscar token e chave do dispositivo.
- 💾 Token e chave ficam em cache local (`%LOCALAPPDATA%\Ar`), então nas próximas vezes abre já conectado.

## 🚀 Rodando

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Na primeira execução, entre com o e-mail e a senha da conta do app da Midea (SmartHome). O widget descobre o aparelho na rede e guarda as credenciais do dispositivo localmente — elas **não** vão para o repositório (`account.json` e `device.json` estão no `.gitignore`).

### Gerar o executável

```bash
pip install pyinstaller
pyinstaller Ar.spec          # gera dist/Ar/Ar.exe — abrir.bat inicia ele
```

## 🗂️ Estrutura

```
app.py          backend: descoberta, conexão LAN, API exposta ao JS e janela
preview.html    toda a interface (HTML/CSS/JS), também abre sozinha no navegador para prototipar
Ar.spec         build do PyInstaller
plans/          planos de refinamento das animações
```

---

<div align="center">Feito por <a href="https://guilhermemiserski.github.io/">Guilherme Miserski</a></div>
