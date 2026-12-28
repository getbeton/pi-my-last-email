<p align="center">
  <a href="#quick-start"><img src="assets/header.png" alt="pi-my-last-email: a full Pi agent on your own server. Email it a task; it does the work and replies in the thread." width="100%"></a>
</p>

<h1 align="center">pi-my-last-email</h1>

<p align="center">Your own <a href="https://pi.dev">Pi</a> coding agent on a Linux server, and you talk to it by email. One command installs it. It works with any mailbox and with any model that Pi supports.</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#connect-a-model-by-email"><b>/connect</b></a> ·
  <a href="#move-your-setup-to-the-server"><b>Move your setup</b></a> ·
  <a href="#security-model"><b>Security</b></a> ·
  <a href="AGENTS.md"><b>For AI agents</b></a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2563eb" alt="license: MIT"></a>
  <a href="https://github.com/getbeton/pi-my-last-email/actions/workflows/test.yml"><img src="https://github.com/getbeton/pi-my-last-email/actions/workflows/test.yml/badge.svg" alt="tests"></a>
  <a href="https://www.npmjs.com/package/pi-my-last-email"><img src="https://img.shields.io/npm/v/pi-my-last-email?color=2563eb&label=npm" alt="npm: pi-my-last-email"></a>
  <a href="https://pi.dev/packages"><img src="https://img.shields.io/badge/Pi-package-020817" alt="Pi package"></a>
  <a href="#quick-start"><img src="https://img.shields.io/badge/server-Linux-020817" alt="server: Linux"></a>
</p>

<!-- ask-ai:start -->
<p align="center"><sub>Ask AI about this repo</sub></p>
<p align="center">
  <a href="https://claude.ai/new?q=Read%20https%3A%2F%2Fgithub.com%2Fgetbeton%2Fpi-my-last-email%20and%20its%20AGENTS.md.%20Then%20help%20me%20run%20my%20own%20Pi%20agent%20that%20I%20talk%20to%20by%20email%20on%20a%20Linux%20server%3A%20install%20it%20with%20one%20command%2C%20connect%20a%20mailbox%20and%20a%20model%2C%20and%20move%20my%20skills.%20First%20ask%20me%20which%20server%2C%20which%20mailbox%20and%20which%20model%20subscription%20or%20API%20key%20I%20have."><img src="https://img.shields.io/badge/Claude-111111?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyBmaWxsPSIjZmZmZmZmIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGhlaWdodD0iMWVtIiBzdHlsZT0iZmxleDpub25lO2xpbmUtaGVpZ2h0OjEiIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjFlbSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BQ2xhdWRlPC90aXRsZT48cGF0aCBkPSJNNC43MDkgMTUuOTU1bDQuNzItMi42NDcuMDgtLjIzLS4wOC0uMTI4SDkuMmwtLjc5LS4wNDgtMi42OTgtLjA3My0yLjMzOS0uMDk3LTIuMjY2LS4xMjItLjU3MS0uMTIxTDAgMTEuNzg0bC4wNTUtLjM1Mi40OC0uMzIxLjY4Ni4wNiAxLjUyLjEwMyAyLjI3OC4xNTggMS42NTIuMDk3IDIuNDQ5LjI1NWguMzg5bC4wNTUtLjE1Ny0uMTM0LS4wOTgtLjEwMy0uMDk3LTIuMzU4LTEuNTk2LTIuNTUyLTEuNjg4LTEuMzM2LS45NzItLjcyNC0uNDkxLS4zNjQtLjQ2Mi0uMTU4LTEuMDA4LjY1Ni0uNzIyLjg4MS4wNi4yMjUuMDYxLjg5My42ODYgMS45MDggMS40NzYgMi40OTEgMS44MzMuMzY1LjMwNC4xNDUtLjEwMy4wMTktLjA3My0uMTY0LS4yNzQtMS4zNTUtMi40NDYtMS40NDYtMi40OS0uNjQ0LTEuMDMyLS4xNy0uNjE5YTIuOTcgMi45NyAwIDAxLS4xMDQtLjcyOUw2LjI4My4xMzQgNi42OTYgMGwuOTk2LjEzNC40Mi4zNjQuNjIgMS40MTQgMS4wMDIgMi4yMjkgMS41NTUgMy4wMy40NTYuODk4LjI0My44MzIuMDkxLjI1NWguMTU4VjkuMDFsLjEyOC0xLjcwNi4yMzctMi4wOTUuMjMtMi42OTUuMDgtLjc2LjM3Ni0uOTEuNzQ3LS40OTIuNTg0LjI4LjQ4LjY4NS0uMDY3LjQ0NC0uMjg2IDEuODUxLS41NTkgMi45MDMtLjM2NCAxLjk0MmguMjEybC4yNDMtLjI0Mi45ODUtMS4zMDYgMS42NTItMi4wNjQuNzMtLjgyLjg1LS45MDQuNTQ3LS40MzFoMS4wMzNsLjc2IDEuMTI5LS4zNCAxLjE2Ni0xLjA2NCAxLjM0Ny0uODgxIDEuMTQyLTEuMjY0IDEuNy0uNzkgMS4zNi4wNzMuMTEuMTg4LS4wMiAyLjg1Ni0uNjA2IDEuNTQzLS4yOCAxLjg0MS0uMzE1LjgzMy4zODguMDkxLjM5NS0uMzI4LjgwNy0xLjk2OS40ODYtMi4zMDkuNDYyLTMuNDM5LjgxMy0uMDQyLjAzLjA0OS4wNjEgMS41NDkuMTQ2LjY2Mi4wMzZoMS42MjJsMy4wMi4yMjUuNzkuNTIyLjQ3NC42MzgtLjA3OS40ODUtMS4yMTUuNjItMS42NC0uMzg5LTMuODI5LS45MS0xLjMxMi0uMzI5aC0uMTgydi4xMWwxLjA5MyAxLjA2OCAyLjAwNiAxLjgxIDIuNTA5IDIuMzMuMTI3LjU3OC0uMzIyLjQ1NS0uMzQtLjA0OS0yLjIwNS0xLjY1Ny0uODUxLS43NDctMS45MjYtMS42MmgtLjEyOHYuMTdsLjQ0NC42NDkgMi4zNDUgMy41MjEuMTIyIDEuMDgtLjE3LjM1My0uNjA4LjIxMy0uNjY4LS4xMjItMS4zNzQtMS45MjUtMS40MTUtMi4xNjctMS4xNDMtMS45NDMtLjE0LjA4LS42NzQgNy4yNTQtLjMxNi4zNy0uNzI5LjI4LS42MDctLjQ2MS0uMzIyLS43NDcuMzIyLTEuNDc2LjM4OS0xLjkyNC4zMTUtMS41My4yODYtMS45LjE3LS42MzItLjAxMi0uMDQyLS4xNC4wMTgtMS40MzQgMS45NjctMi4xOCAyLjk0NS0xLjcyNiAxLjg0NS0uNDE0LjE2NC0uNzE3LS4zNy4wNjctLjY2Mi40MDEtLjU4OSAyLjM4OC0zLjAzNiAxLjQ0LTEuODgyLjkzLTEuMDg2LS4wMDYtLjE1OGgtLjA1NUw0LjEzMiAxOC41NmwtMS4xMy4xNDYtLjQ4Ny0uNDU2LjA2MS0uNzQ2LjIzMS0uMjQzIDEuOTA4LTEuMzEyLS4wMDYuMDA2eiI%2BPC9wYXRoPjwvc3ZnPg%3D%3D" alt="Ask Claude about this repo" height="28"></a>
  <a href="https://chatgpt.com/?q=Read%20https%3A%2F%2Fgithub.com%2Fgetbeton%2Fpi-my-last-email%20and%20its%20AGENTS.md.%20Then%20help%20me%20run%20my%20own%20Pi%20agent%20that%20I%20talk%20to%20by%20email%20on%20a%20Linux%20server%3A%20install%20it%20with%20one%20command%2C%20connect%20a%20mailbox%20and%20a%20model%2C%20and%20move%20my%20skills.%20First%20ask%20me%20which%20server%2C%20which%20mailbox%20and%20which%20model%20subscription%20or%20API%20key%20I%20have."><img src="https://img.shields.io/badge/ChatGPT-111111?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyBmaWxsPSIjZmZmZmZmIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGhlaWdodD0iMWVtIiBzdHlsZT0iZmxleDpub25lO2xpbmUtaGVpZ2h0OjEiIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjFlbSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BT3BlbkFJPC90aXRsZT48cGF0aCBkPSJNOS4yMDUgOC42NTh2LTIuMjZjMC0uMTkuMDcyLS4zMzMuMjM4LS40MjhsNC41NDMtMi42MTZjLjYxOS0uMzU3IDEuMzU2LS41MjMgMi4xMTctLjUyMyAyLjg1NCAwIDQuNjYyIDIuMjEyIDQuNjYyIDQuNTY2IDAgLjE2NyAwIC4zNTctLjAyNC41NDdsLTQuNzEtMi43NTlhLjc5Ny43OTcgMCAwMC0uODU2IDBsLTUuOTcgMy40NzN6bTEwLjYwOSA4LjhWMTIuMDZjMC0uMzMzLS4xNDMtLjU3LS40MjktLjczN2wtNS45Ny0zLjQ3MyAxLjk1LTEuMTE4YS40MzMuNDMzIDAgMDEuNDc2IDBsNC41NDMgMi42MTdjMS4zMDkuNzYgMi4xODkgMi4zNzggMi4xODkgMy45NDggMCAxLjgwOC0xLjA3IDMuNDczLTIuNzYgNC4xNjN6TTcuODAyIDEyLjcwM2wtMS45NS0xLjE0MmMtLjE2Ny0uMDk1LS4yMzktLjIzOC0uMjM5LS40MjhWNS44OTljMC0yLjU0NSAxLjk1LTQuNDcyIDQuNTkxLTQuNDcyIDEgMCAxLjkyNy4zMzMgMi43MTIuOTI4TDguMjMgNS4wNjdjLS4yODUuMTY2LS40MjguNDA0LS40MjguNzM3djYuODk4ek0xMiAxNS4xMjhsLTIuNzk1LTEuNTd2LTMuMzNMMTIgOC42NThsMi43OTUgMS41N3YzLjMzTDEyIDE1LjEyOHptMS43OTYgNy4yM2MtMSAwLTEuOTI3LS4zMzItMi43MTItLjkyN2w0LjY4Ni0yLjcxMmMuMjg1LS4xNjYuNDI4LS40MDQuNDI4LS43Mzd2LTYuODk4bDEuOTc0IDEuMTQyYy4xNjcuMDk1LjIzOC4yMzguMjM4LjQyOHY1LjIzM2MwIDIuNTQ1LTEuOTc0IDQuNDcyLTQuNjE0IDQuNDcyem0tNS42MzctNS4zMDNsLTQuNTQ0LTIuNjE3Yy0xLjMwOC0uNzYxLTIuMTg4LTIuMzc4LTIuMTg4LTMuOTQ4QTQuNDgyIDQuNDgyIDAgMDE0LjIxIDYuMzI3djUuNDIzYzAgLjMzMy4xNDMuNTcxLjQyOC43MzhsNS45NDcgMy40NDktMS45NSAxLjExOGEuNDMyLjQzMiAwIDAxLS40NzYgMHptLS4yNjIgMy45Yy0yLjY4OCAwLTQuNjYyLTIuMDIxLTQuNjYyLTQuNTE5IDAtLjE5LjAyNC0uMzguMDQ3LS41N2w0LjY4NiAyLjcxYy4yODYuMTY3LjU3MS4xNjcuODU2IDBsNS45Ny0zLjQ0OHYyLjI2YzAgLjE5LS4wNy4zMzMtLjIzNy40MjhsLTQuNTQzIDIuNjE2Yy0uNjE5LjM1Ny0xLjM1Ni41MjMtMi4xMTcuNTIzem01Ljg5OSAyLjgzYTUuOTQ3IDUuOTQ3IDAgMDA1LjgyNy00Ljc1NkMyMi4yODcgMTguMzM5IDI0IDE1Ljg0IDI0IDEzLjI5NmMwLTEuNjY1LS43MTMtMy4yODItMS45OTgtNC40NDguMTE5LS41LjE5LS45OTkuMTktMS40OTggMC0zLjQwMS0yLjc1OS01Ljk0Ny01Ljk0Ni01Ljk0Ny0uNjQyIDAtMS4yNi4wOTUtMS44OC4zMUE1Ljk2MiA1Ljk2MiAwIDAwMTAuMjA1IDBhNS45NDcgNS45NDcgMCAwMC01LjgyNyA0Ljc1N0MxLjcxMyA1LjQ0NyAwIDcuOTQ1IDAgMTAuNDljMCAxLjY2Ni43MTMgMy4yODMgMS45OTggNC40NDgtLjExOS41LS4xOSAxLS4xOSAxLjQ5OSAwIDMuNDAxIDIuNzU5IDUuOTQ2IDUuOTQ2IDUuOTQ2LjY0MiAwIDEuMjYtLjA5NSAxLjg4LS4zMDlhNS45NiA1Ljk2IDAgMDA0LjE2MiAxLjcxM3oiPjwvcGF0aD48L3N2Zz4%3D" alt="Ask ChatGPT about this repo" height="28"></a>
  <a href="https://www.google.com/search?udm=50&q=Read%20https%3A%2F%2Fgithub.com%2Fgetbeton%2Fpi-my-last-email%20and%20its%20AGENTS.md.%20Then%20help%20me%20run%20my%20own%20Pi%20agent%20that%20I%20talk%20to%20by%20email%20on%20a%20Linux%20server%3A%20install%20it%20with%20one%20command%2C%20connect%20a%20mailbox%20and%20a%20model%2C%20and%20move%20my%20skills.%20First%20ask%20me%20which%20server%2C%20which%20mailbox%20and%20which%20model%20subscription%20or%20API%20key%20I%20have."><img src="https://img.shields.io/badge/Gemini-111111?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyBmaWxsPSIjZmZmZmZmIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGhlaWdodD0iMWVtIiBzdHlsZT0iZmxleDpub25lO2xpbmUtaGVpZ2h0OjEiIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjFlbSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BR2VtaW5pPC90aXRsZT48cGF0aCBkPSJNMjAuNjE2IDEwLjgzNWExNC4xNDcgMTQuMTQ3IDAgMDEtNC40NS0zLjAwMSAxNC4xMTEgMTQuMTExIDAgMDEtMy42NzgtNi40NTIuNTAzLjUwMyAwIDAwLS45NzUgMCAxNC4xMzQgMTQuMTM0IDAgMDEtMy42NzkgNi40NTIgMTQuMTU1IDE0LjE1NSAwIDAxLTQuNDUgMy4wMDFjLS42NS4yOC0xLjMxOC41MDUtMi4wMDIuNjc4YS41MDIuNTAyIDAgMDAwIC45NzVjLjY4NC4xNzIgMS4zNS4zOTcgMi4wMDIuNjc3YTE0LjE0NyAxNC4xNDcgMCAwMTQuNDUgMy4wMDEgMTQuMTEyIDE0LjExMiAwIDAxMy42NzkgNi40NTMuNTAyLjUwMiAwIDAwLjk3NSAwYy4xNzItLjY4NS4zOTctMS4zNTEuNjc3LTIuMDAzYTE0LjE0NSAxNC4xNDUgMCAwMTMuMDAxLTQuNDUgMTQuMTEzIDE0LjExMyAwIDAxNi40NTMtMy42NzguNTAzLjUwMyAwIDAwMC0uOTc1IDEzLjI0NSAxMy4yNDUgMCAwMS0yLjAwMy0uNjc4eiI%2BPC9wYXRoPjwvc3ZnPg%3D%3D" alt="Ask Gemini about this repo" height="28"></a>
  <a href="https://grok.com/?q=Read%20https%3A%2F%2Fgithub.com%2Fgetbeton%2Fpi-my-last-email%20and%20its%20AGENTS.md.%20Then%20help%20me%20run%20my%20own%20Pi%20agent%20that%20I%20talk%20to%20by%20email%20on%20a%20Linux%20server%3A%20install%20it%20with%20one%20command%2C%20connect%20a%20mailbox%20and%20a%20model%2C%20and%20move%20my%20skills.%20First%20ask%20me%20which%20server%2C%20which%20mailbox%20and%20which%20model%20subscription%20or%20API%20key%20I%20have."><img src="https://img.shields.io/badge/Grok-111111?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyBmaWxsPSIjZmZmZmZmIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGhlaWdodD0iMWVtIiBzdHlsZT0iZmxleDpub25lO2xpbmUtaGVpZ2h0OjEiIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjFlbSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BR3JvazwvdGl0bGU%2BPHBhdGggZD0iTTkuMjcgMTUuMjlsNy45NzgtNS44OTdjLjM5MS0uMjkuOTUtLjE3NyAxLjEzNy4yNzIuOTggMi4zNjkuNTQyIDUuMjE1LTEuNDEgNy4xNjktMS45NTEgMS45NTQtNC42NjcgMi4zODItNy4xNDkgMS40MDZsLTIuNzExIDEuMjU3YzMuODg5IDIuNjYxIDguNjExIDIuMDAzIDExLjU2Mi0uOTUzIDIuMzQxLTIuMzQ0IDMuMDY2LTUuNTM5IDIuMzg4LTguNDJsLjAwNi4wMDdjLS45ODMtNC4yMzIuMjQyLTUuOTI0IDIuNzUtOS4zODMuMDYtLjA4Mi4xMi0uMTY0LjE3OS0uMjQ4bC0zLjMwMSAzLjMwNXYtLjAxTDkuMjY3IDE1LjI5Mk03LjYyMyAxNi43MjNjLTIuNzkyLTIuNjctMi4zMS02LjgwMS4wNzEtOS4xODQgMS43NjEtMS43NjMgNC42NDctMi40ODMgNy4xNjYtMS40MjVsMi43MDUtMS4yNWE3LjgwOCA3LjgwOCAwIDAwLTEuODI5LTFBOC45NzUgOC45NzUgMCAwMDUuOTg0IDUuODNjLTIuNTMzIDIuNTM2LTMuMzMgNi40MzYtMS45NjIgOS43NjQgMS4wMjIgMi40ODctLjY1MyA0LjI0Ni0yLjM0IDYuMDIyLS41OTkuNjMtMS4xOTkgMS4yNTktMS42ODIgMS45MjVsNy42Mi02LjgxNSI%2BPC9wYXRoPjwvc3ZnPg%3D%3D" alt="Ask Grok about this repo" height="28"></a>
  <a href="https://www.perplexity.ai/search?q=Read%20https%3A%2F%2Fgithub.com%2Fgetbeton%2Fpi-my-last-email%20and%20its%20AGENTS.md.%20Then%20help%20me%20run%20my%20own%20Pi%20agent%20that%20I%20talk%20to%20by%20email%20on%20a%20Linux%20server%3A%20install%20it%20with%20one%20command%2C%20connect%20a%20mailbox%20and%20a%20model%2C%20and%20move%20my%20skills.%20First%20ask%20me%20which%20server%2C%20which%20mailbox%20and%20which%20model%20subscription%20or%20API%20key%20I%20have."><img src="https://img.shields.io/badge/Perplexity-111111?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyBmaWxsPSIjZmZmZmZmIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGhlaWdodD0iMWVtIiBzdHlsZT0iZmxleDpub25lO2xpbmUtaGVpZ2h0OjEiIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjFlbSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BUGVycGxleGl0eTwvdGl0bGU%2BPHBhdGggZD0iTTE5Ljc4NSAwdjcuMjcySDIyLjVWMTcuNjJoLTIuOTM1VjI0bC03LjAzNy02LjE5NHY2LjE0NWgtMS4wOTF2LTYuMTUyTDQuMzkyIDI0di02LjQ2NUgxLjVWNy4xODhoMi44ODRWMGw3LjA1MyA2LjQ5NFYuMTloMS4wOXY2LjQ5TDE5Ljc4NiAwem0tNy4yNTcgOS4wNDR2Ny4zMTlsNS45NDYgNS4yMzRWMTQuNDRsLTUuOTQ2LTUuMzk3em0tMS4wOTktLjA4bC01Ljk0NiA1LjM5OHY3LjIzNWw1Ljk0Ni01LjIzNFY4Ljk2NXptOC4xMzYgNy41OGgxLjg0NFY4LjM0OUgxMy40Nmw2LjEwNSA1LjU0djIuNjU1em0tOC45ODItOC4yOEgyLjU5djguMTk1aDEuOHYtMi41NzZsNi4xOTItNS42MnpNNS40NzUgMi40NzZ2NC43MWg1LjExNWwtNS4xMTUtNC43MXptMTMuMjE5IDBsLTUuMTE1IDQuNzFoNS4xMTV2LTQuNzF6Ij48L3BhdGg%2BPC9zdmc%2B" alt="Ask Perplexity about this repo" height="28"></a>
  <a href="https://github.com/copilot?prompt=Read%20https%3A%2F%2Fgithub.com%2Fgetbeton%2Fpi-my-last-email%20and%20its%20AGENTS.md.%20Then%20help%20me%20run%20my%20own%20Pi%20agent%20that%20I%20talk%20to%20by%20email%20on%20a%20Linux%20server%3A%20install%20it%20with%20one%20command%2C%20connect%20a%20mailbox%20and%20a%20model%2C%20and%20move%20my%20skills.%20First%20ask%20me%20which%20server%2C%20which%20mailbox%20and%20which%20model%20subscription%20or%20API%20key%20I%20have."><img src="https://img.shields.io/badge/Copilot-111111?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyBmaWxsPSIjZmZmZmZmIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGhlaWdodD0iMWVtIiBzdHlsZT0iZmxleDpub25lO2xpbmUtaGVpZ2h0OjEiIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjFlbSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU%2BR2l0aHViQ29waWxvdDwvdGl0bGU%2BPHBhdGggZD0iTTE5LjI0NSA1LjM2NGMxLjMyMiAxLjM2IDEuODc3IDMuMjE2IDIuMTEgNS44MTcuNjIyIDAgMS4yLjEzNSAxLjU5Mi42NTRsLjczLjk2NGMuMjEuMjc4LjMyMy42MS4zMjMuOTU1djIuNjJjMCAuMzM5LS4xNzMuNjY5LS40NTMuODY4QzIwLjIzOSAxOS42MDIgMTYuMTU3IDIxLjUgMTIgMjEuNWMtNC42IDAtOS4yMDUtMi41ODMtMTEuNTQ3LTQuMjU4LS4yOC0uMi0uNDUyLS41My0uNDUzLS44Njh2LTIuNjJjMC0uMzQ1LjExMy0uNjc5LjMyMS0uOTU2bC43My0uOTYzYy4zOTItLjUxNy45NzQtLjY1NCAxLjU5My0uNjU0bC4wMjktLjI5N2MuMjUtMi40NDYuODEtNC4yMTMgMi4wODItNS41MiAyLjQ2MS0yLjU0IDUuNzEtMi44NTEgNy4xNDYtMi44NjRoLjE5OGMxLjQzNi4wMTMgNC42ODUuMzIzIDcuMTQ2IDIuODY0em0tNy4yNDQgNC4zMjhjLS4yODQgMC0uNjEzLjAxNi0uOTYyLjA1LS4xMjMuNDQ3LS4zMDUuODUtLjU3IDEuMTA4LTEuMDUgMS4wMjMtMi4zMTYgMS4xOC0yLjk5NCAxLjE4LS42MzggMC0xLjMwNi0uMTMtMS44NTEtLjQ2NC0uNTE2LjE2NS0xLjAxMi40MDMtMS4wNDQuOTk2YTY1Ljg4MiA2NS44ODIgMCAwMC0uMDYzIDIuODg0bC0uMDAyLjQ4Yy0uMDAyLjU2My0uMDA1IDEuMTI2LS4wMTMgMS42OS4wMDIuMzI2LjIwNC42My41MS43NjUgMi40ODIgMS4xMDIgNC44MyAxLjY1NyA2Ljk5IDEuNjU3IDIuMTU2IDAgNC41MDQtLjU1NSA2Ljk4NS0xLjY1N2EuODU0Ljg1NCAwIDAwLjUxLS43NjZjLjAzLTEuNjgyLjAwNi0zLjM3Mi0uMDc2LTUuMDUzLS4wMzEtLjU5Ni0uNTI4LS44My0xLjA0Ni0uOTk2LS41NDYuMzMzLTEuMjEyLjQ2NC0xLjg1LjQ2NC0uNjc3IDAtMS45NDItLjE1Ny0yLjk5My0xLjE4LS4yNjYtLjI1OC0uNDQ3LS42NjEtLjU3LTEuMTA4LS4zMi0uMDMyLS42NC0uMDQ5LS45Ni0uMDV6bS0yLjUyNSA0LjAxM2MuNTM5IDAgLjk3Ni40MjYuOTc2Ljk1djEuNzUzYzAgLjUyNS0uNDM3Ljk1LS45NzYuOTVhLjk2NC45NjQgMCAwMS0uOTc2LS45NXYtMS43NTJjMC0uNTI1LjQzNy0uOTUxLjk3Ni0uOTUxem01IDBjLjUzOSAwIC45NzYuNDI2Ljk3Ni45NXYxLjc1M2MwIC41MjUtLjQzNy45NS0uOTc2Ljk1YS45NjQuOTY0IDAgMDEtLjk3Ni0uOTV2LTEuNzUyYzAtLjUyNS40MzctLjk1MS45NzYtLjk1MXpNNy42MzUgNS4wODdjLTEuMDUuMTAyLTEuOTM1LjQzOC0yLjM4NS45MDYtLjk3NSAxLjAzNy0uNzY1IDMuNjY4LS4yMSA0LjIyNC40MDUuMzk0IDEuMTcuNjU3IDEuOTk1LjY1N2guMDljLjY0OS0uMDEzIDEuNzg1LS4xNzYgMi43My0xLjExLjQzNS0uNDEuNzA1LTEuNDMzLjY3NS0yLjQ3LS4wMy0uODM0LS4yNy0xLjUyLS42My0xLjgxMy0uMzktLjMzNi0xLjI3NS0uNDgyLTIuMjY1LS4zOTR6bTYuNDY1LjM5NGMtLjM2LjI5Mi0uNi45OC0uNjMgMS44MTMtLjAzIDEuMDM3LjI0IDIuMDYuNjc1IDIuNDcuOTY4Ljk1NyAyLjEzNiAxLjEwNCAyLjc3NiAxLjExaC4wNDRjLjgyNSAwIDEuNTktLjI2MyAxLjk5NS0uNjU3LjU1NS0uNTU2Ljc2NS0zLjE4Ny0uMjEtNC4yMjQtLjQ1LS40NjgtMS4zMzUtLjgwNC0yLjM4NS0uOTA2LS45OS0uMDg4LTEuODc1LjA1OC0yLjI2NS4zOTR6TTEyIDcuNjE1Yy0uMjQgMC0uNTI1LjAxNS0uODQuMDQ0LjAzLjE2LjA0NS4zMzYuMDYuNTI2bC0uMDAxLjE1OWEyLjk0IDIuOTQgMCAwMS0uMDE0LjI1Yy4yMjUtLjAyMi40MjUtLjAyNy42MTItLjAyOGguMzY2Yy4xODcgMCAuMzg3LjAwNi42MTIuMDI4LS4wMTUtLjE0Ni0uMDE1LS4yNzctLjAxNS0uNDA5LjAxNS0uMTkuMDMtLjM2NS4wNi0uNTI2YTkuMjkgOS4yOSAwIDAwLS44NC0uMDQ0eiI%2BPC9wYXRoPjwvc3ZnPg%3D%3D" alt="Ask Copilot about this repo" height="28"></a>
</p>
<!-- ask-ai:end -->

---

You write an email. Your agent replies "Accepted", works on the task with a shell, your skills and your keys, and sends one report to the same thread. Reply to continue: each thread is one Pi session. Every report and every "Accepted" reply ends with "Sent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>", so a forwarded mail shows where the agent comes from.

```text
From: you@example.com                    To: pi@example.com
Subject: Weekly numbers

Pull last week's signups from the DB, compare them with the week before, and send me a chart.

------------------------------------------------------------------------------------------
From: Pi <pi@example.com>                Subject: Re: Weekly numbers

Signups: 412 last week, 371 the week before (+11%). The jump is on Tuesday (launch post).
Chart attached. Query saved to reports/2026-12-07-signups.sql (commit 3f2a91c).

--
Sent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>
```

> [!IMPORTANT]
> The agent runs a shell on your server. A mail runs it only when it comes from an allowed address **and** carries a valid DKIM signature of that address's domain. Forwarded mail, attachments and web pages can still carry instructions (prompt injection). Give the server only the keys that the agent needs. Details: [Security model](#security-model).

## Why email

- Every device already has it: phone, laptop, a colleague's forward. No app, no bot account, no open port.
- Threads are sessions. The history, the attachments and the replies stay where you already search.
- Long jobs fit: the agent can work for hours and answer when it is done.
- Any model: a ChatGPT, Claude, Copilot, Grok, Kimi or Meta subscription, or an API key from 30+ providers. Change it by email with `/model`.

## Quick start

1. Get a Linux server (Ubuntu, Debian, Fedora, Alpine, Arch or openSUSE; x86_64 or arm64; 2 GB RAM is enough) and a mailbox only for the agent (Gmail, Fastmail, any IMAP/SMTP, or Resend).
2. Install:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/install.sh | sudo bash
   ```

   The wizard asks for the mailbox, your addresses, the workspace and the model.
3. Mail `/connect` to the agent address. It answers with the providers and a sign-in link. Then send a task.

As root, the installer adds system packages and Node.js 24, makes the user `agent` (no sudo) with systemd linger, adds 4 GB swap when RAM is below 3 GB, installs Pi and a Python venv, and starts the wizard. Without root it installs into your own `~/.local`. Run it again to repair or update. Options: `--user NAME`, `--ref REF`, `--repo URL`, `--no-setup`, `--pi-version V` (or `PMLE_USER`, `PMLE_REF`, `PMLE_REPO`, `PMLE_NO_SETUP=1`, `PMLE_PI_VERSION`).

An AI agent can do all of it for you: point it at [AGENTS.md](AGENTS.md), or use the "Ask AI" buttons above.

## What you get

| | |
|---|---|
| Full Pi agent | Shell, files, git, your skills, extensions and prompts. One Pi session per email thread |
| Any mailbox | IMAP + SMTP (Gmail, Fastmail, Migadu, Zoho, Yandex, iCloud, any server), Resend, SendGrid as sender, SendGrid Inbound Parse as receiver |
| Any model | `/connect` signs in to a subscription or stores an API key through `pi auth login`. `/model` switches. A fallback model takes over on a usage limit |
| Trust check | Allowed senders, DKIM verified on the raw message, freshness, replay and auto-reply guards |
| Attachments | In: saved for the agent. Out: the agent writes `ATTACH: /path` |
| Your setup | `export` sends your skills, Pi settings, chosen key files and repos to the server over SSH |
| Git sync | Commit, secret scan (gitleaks), rebase and push every 15 minutes |
| Restarts | A stopped turn continues in its session after a restart |
| Notices | Errors and dropped mail to your inbox or Telegram |

## Connect a model by email

Mail one line to the agent:

| Line | What happens |
|---|---|
| `/connect` | The list of providers |
| `/connect openai-codex` | ChatGPT Plus/Pro (Codex models): you get a link and a device code |
| `/connect github-copilot`, `/connect xai`, `/connect kimi-coding`, `/connect meta` | Device code: approve on the provider's site; the agent writes when Pi has the login |
| `/connect anthropic`, `/connect openai`, `/connect openrouter`, `/connect google-ai-ultra` | Sign-in link: approve, then reply with the code (or the address from the browser bar) |
| `/connect claude` | Claude Pro/Max through Claude Code: installs Claude Code and `pi-claude-agent-sdk`, then the Anthropic sign-in |
| `/connect deepseek sk-...` | An API key for any Pi provider (OpenAI, Anthropic, Gemini, xAI, OpenRouter, Mistral, Groq, ...) |
| `/models` | The models that have a login |
| `/model xai/grok-4.7` | The default model (checked before it is saved) |
| `/grok` (first line of a task) | A model alias for this thread (`MODEL_ALIASES`) |

The bridge handles these lines itself; the model never sees them. A mail with a key or a sign-in code is deleted from the agent mailbox (IMAP) after the bridge reads it. Delete it from your Sent folder too.

> [!NOTE]
> Use your own subscription for your own agent. Most plans do not permit other people on your login. Anthropic permits a Claude Pro/Max plan in third-party tools only through Claude Code, which is what `/connect claude` sets up.

## Mailbox

| Provider | Settings | Note |
|---|---|---|
| Gmail / Google Workspace | imap.gmail.com:993, smtp.gmail.com:465 | App password (2-step verification on) |
| Fastmail | imap.fastmail.com:993, smtp.fastmail.com:465 | App password |
| Migadu, Zoho, Yandex, iCloud | presets in the wizard | App password where the provider has one |
| Resend | `MAIL_IN=resend`, `MAIL_OUT=resend` | Your domain receives and sends through Resend |
| SendGrid (send) | `MAIL_OUT=sendgrid`, `SENDGRID_API_KEY`, `FROM_ADDRESS` | Any inbound; the From domain must be authenticated in SendGrid |
| SendGrid (receive) | `MAIL_IN=postgres` | Inbound Parse -> a small webhook -> a Postgres table: [contrib/sendgrid-inbound-parse](contrib/sendgrid-inbound-parse) |
| Any other | IMAP 993 (TLS) or 143 (STARTTLS); SMTP 465 or 587 | `IMAP_TLS`, `SMTP_TLS`: ssl, starttls, none |
| Microsoft 365 as the agent mailbox | not supported yet | Microsoft turned off password login for IMAP/SMTP; OAuth is open work |

Senders on Microsoft 365 are supported: set `DKIM_REQUIRE_TO=0` (the wizard asks), because Microsoft's DKIM signature does not cover the To header. SMTP relays (Amazon SES, Postmark, Mailgun) work as `MAIL_OUT=smtp`.

## Use

- Write to the agent address from an allowed address. A new thread is a new session. A reply continues it.
- Attachments go to `~/.local/share/pi-my-last-email/inbox/<session>/`; the agent gets their paths.
- The agent attaches files with lines `ATTACH: /absolute/path` (25 MB in total).
- The agent starts a new mail to an allowed person with `pi-my-last-email send --to ... --subject ... --body-file ...`.
- From a shell on the server: `pi-my-last-email inject <session> "text"` runs a turn in that thread and mails the report there.
- Standing instructions: `~/.config/pi-my-last-email/system-prompt.md`. Project context: `AGENTS.md` in the workspace.

## Move your setup to the server

Run this on your own machine (macOS or Linux; needs bash, tar, ssh and, for Pi settings, node):

```bash
npx pi-my-last-email export --to ubuntu@server --dry-run            # show what goes
npx pi-my-last-email export --to ubuntu@server \
  --secret ~/.config/gh/hosts.yml --secret ~/.secrets/openai.env \
  --agent-env ~/.secrets/agent-tools.env \
  --sync-repo git@github.com:me/notes.git=~/workspace \
  --repo git@github.com:me/scripts.git
```

- Goes by default: `~/.pi/agent/{settings.json, models.json, AGENTS.md, extensions, prompts, skills, themes, mcp.json}`, `~/.agents/skills`, `~/.claude/skills`, and every skill folder and local package that `settings.json` names. Symlinks are resolved: the export lists each link with its target, leaves out broken links, and stops when a target is outside your home. `.git`, `node_modules` and `__pycache__` stay out.
- Goes only when you name it: `--secret PATH` (each key file; mode 600 on the server), `--include PATH` (any other path in your home), `--agent-env FILE` (KEY=value lines for the agent shell), `--repo URL[=PATH]` (cloned), `--sync-repo URL[=PATH]` (cloned and synced), `--with-pi-auth` (your Pi `auth.json`).
- The export streams over SSH into `sudo -iu agent pi-my-last-email import -`. Nothing is written to disk on the way. `--as NAME` for another user, `--out file.tgz` for a file.
- The import changes your machine's absolute paths in Pi's JSON files to the server's home, installs the Pi packages from `settings.json`, and lists the paths that still do not exist.

> [!CAUTION]
> If you copy `auth.json` with `--with-pi-auth`, the server and your machine share one refresh token. Some providers rotate refresh tokens, and then one of the two machines loses its login. A separate `/connect` from the server is safer.

## Git sync

`SYNC_REPOS` is a comma-separated list of repo folders. Every 15 minutes (systemd timer) `pi-my-last-email sync`:

1. Stages all changes. When `gitleaks` is installed, scans them; a finding stops the commit and sends a notice.
2. Commits as `pi-my-last-email <agent address>`.
3. Fetches, rebases on the remote branch and pushes. A conflict stops the rebase and sends a notice; nothing is lost.

The repo must be on a branch other than `main` or `master` (for example `agent`), unless `SYNC_ALLOW_MAIN=1`: a push to the main branch of a code repo can start CI or a deploy. Git access: a GitHub fine-grained token with "Contents: read and write" on the chosen repos, then `gh auth login --with-token` and `gh auth setup-git`.

## Security model

The agent has a shell. Treat the server as the agent's machine, not yours.

- A mail runs the agent only when all are true: one From address in `ALLOWED_SENDERS`; one copy of each of From, To, Cc, Date, Message-ID and Subject; a valid DKIM signature with `d=` the From domain, without `l=`, that covers From, Date and Message-ID (and To or Cc, unless `DKIM_REQUIRE_TO=0`); an agent address in a signed To or Cc; Date not older than 72 h; a Message-ID and a signature not seen before; not an auto-reply. The bridge checks DKIM itself on the raw message with dkimpy. It does not trust a header that a mail server added. Gmail, Google Workspace, Microsoft 365 and Fastmail sign these headers.
- `DKIM_SELECTORS="example.com=selector1,selector2"` accepts only these keys for a domain. Use it when a sending service (SendGrid, Mailchimp) can also sign for your domain and the agent holds that service's key.
- `ADMINS="you@example.com"`: only these addresses may send `/connect`, `/model`, `/models` or a model alias. The other allowed senders are users: they get a refusal for a command, and the prompt tells the model the role of each sender. Not set = every allowed sender is an admin. Set but with no address in it = nobody is an admin (`check` fails). The role in the prompt is advice to the model; a hard limit needs file permissions (run the agent shell as a Unix user that cannot write the config).
- `SPF_DOMAINS="example.ru"` with `SPF_RECEIVER="receive.forge.rmta.net"`: for a sender domain that does not sign with DKIM, accept the SPF pass that the receiving server wrote above its own top `Received` header (Resend writes `Received-SPF`). This is weaker than DKIM: anyone who can send through that domain's mail servers can use the address. Opt-in per domain.
- Mail that fails the check gets no reply. When the sender is allowed, you get a notice with the reason.
- The server needs no open port. The bridge polls the mailbox.
- The agent shell gets `agent.env`, not `config.env`. The agent runs as the same Unix user, so it can still read `config.env`. Use a mailbox that is only for the agent, and `!command` values (below) to keep keys in a vault.
- Known limit: when `DKIM_REQUIRE_TO=0`, a person who got a real mail from you in the last 72 h can resend it to the agent. The body stays your text, and the reply goes to you.

Report a vulnerability: [SECURITY.md](SECURITY.md).

## Operate

```bash
pi-my-last-email status | logs | start | stop | restart
pi-my-last-email check [--turn]       # config, mailbox, SMTP, model logins; --turn runs one short turn
pi-my-last-email login                # model login in the terminal (or mail /connect)
pi-my-last-email update               # git pull, venv upgrade, restart
pi --session-dir ~/.local/share/pi-my-last-email/sessions --session <id>    # open a thread in the Pi TUI
```

No systemd (containers, WSL): `nohup pi-my-last-email run >> ~/.local/state/pi-my-last-email/run.log 2>&1 &`.

<details>
<summary><b>Files</b></summary>

| What | Where |
|---|---|
| Code | `~/.local/share/pi-my-last-email/app` |
| Config (mailbox, model, senders) | `~/.config/pi-my-last-email/config.env` (600) |
| Agent shell env (tool keys) | `~/.config/pi-my-last-email/agent.env` (600) |
| Agent instructions | `~/.config/pi-my-last-email/system-prompt.md` |
| Sessions, inbound attachments | `~/.local/share/pi-my-last-email/{sessions,inbox}` |
| State, log | `~/.local/state/pi-my-last-email/{state.json,log/YYYY-MM.jsonl}` |
| Units | `~/.config/systemd/user/pi-my-last-email{.service,-sync.service,-sync.timer}` |

</details>

<details>
<summary><b>Config reference</b></summary>

`config.env` is KEY=value lines. The bridge reads it for each mail, so a change needs no restart (`WORKERS` needs one). A value that starts with `!` is the output of that command, for example `RESEND_API_KEY=!jq -r .api_key ~/.secrets/resend.json`.

| Key | Default | What |
|---|---|---|
| `AGENT_ADDRESS`, `AGENT_NAME` | -, `Pi` | The agent mailbox and display name |
| `FROM_ADDRESS` | `AGENT_ADDRESS` | Another From address; Reply-To then stays `AGENT_ADDRESS` |
| `EXTRA_AGENT_ADDRESSES` | | Other addresses that reach the same mailbox |
| `MAIL_IN`, `MAIL_OUT` | `imap`, `smtp` | In: `imap`, `resend`, `postgres`. Out: `smtp`, `resend`, `sendgrid` |
| `IMAP_HOST`, `IMAP_PORT`, `IMAP_USER`, `IMAP_PASSWORD`, `IMAP_FOLDER`, `IMAP_TLS` | -, 993, address, -, INBOX, by port | |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_TLS` | -, 465, IMAP values, by port | |
| `RESEND_API_KEY`, `SENDGRID_API_KEY` | | |
| `INBOUND_DB_URL`, `INBOUND_TABLE` | -, `inbound` | For `MAIL_IN=postgres` |
| `ALLOWED_SENDERS`, `PEOPLE` | | Who may give tasks; `PEOPLE="Ann=ann@example.com"` puts names in the prompt |
| `ADMIN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `NOTIFY_EACH` | | Notices by mail or Telegram; `NOTIFY_EACH=1` also notes each reply |
| `DKIM_REQUIRE_TO`, `DKIM_SELECTORS`, `MAX_AGE_HOURS` | 1, -, 72 | Trust check |
| `ATTACH_DIRS` | - | More folders that a report may attach files from (always: home, /tmp, WORKSPACE) |
| `ADMINS` | all allowed senders | Who may send `/connect`, `/model`, `/models` and model aliases |
| `SPF_DOMAINS`, `SPF_RECEIVER` | - | SPF instead of DKIM for these sender domains, from the receiver's own header |
| `WORKSPACE`, `SESSIONS_DIR`, `INBOX_DIR` | `~/workspace`, data dir | |
| `MODEL`, `FALLBACK_MODEL`, `MODEL_ALIASES` | | Pi model ids |
| `PI`, `EXTRA_PATH` | `pi` on PATH | |
| `POLL`, `WORKERS`, `TURN_HOURS` | 30, 2, 4 | Seconds between polls; threads at a time; hours per turn |
| `SIGNATURE` | `-- \nSent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>` | On reports and the "Accepted" reply. Empty = no signature |
| `SYNC_REPOS`, `SYNC_ALLOW_MAIN` | | Git sync: comma-separated repo folders |

</details>

## FAQ

### Why not a Telegram or Slack bot?

Use one if you like. Email needs no bot account, works from every device and every company, keeps long reports readable, and carries attachments both ways.

### Can several people use one agent?

Yes: list them in `ALLOWED_SENDERS`. They share the shell and the keys, so give the agent only what all of them may see. Each person needs their own model login unless you pay per API key.

### Does it work without root?

Yes. The installer puts everything in `~/.local`. For a service that survives a logout, an admin runs `loginctl enable-linger <user>` once.

### Where does the model run?

Wherever your provider runs it. The server runs only Pi, the bridge and the tools.

## Tests

```bash
python3 -m venv /tmp/v && /tmp/v/bin/pip install -r bridge/requirements.txt pymap aiosmtpd
/tmp/v/bin/python tests/e2e.py      # local IMAP + SMTP + DKIM; real `pi auth login` for /connect: 40 checks
/tmp/v/bin/python tests/units.py    # SendGrid, Resend, config; Postgres inbound with PMLE_TEST_PG_URL: 21 checks
```

## Related

- [Pi](https://pi.dev): the coding agent that this runs. [Pi packages](https://pi.dev/packages).
- [Sell to State](https://www.selltostate.com/?utm_source=github&utm_medium=referral&utm_campaign=sts-public-repos&utm_content=pi-my-last-email): the team that built this runs its own agents with it. Government tenders and contract awards from 70+ countries, also as an [MCP server](https://github.com/getbeton/selltostate-mcp).

## Support

- Bugs and ideas: [open an issue](https://github.com/getbeton/pi-my-last-email/issues).
- Security problems: [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). Copyright (c) 2026 PGS Scheben, Inc.
