// FinLit browser extension: the page script.
//
// What it does: when a person selects a short phrase (2 to 80 characters, up to 8 words) it shows a small FinLit button beside the selection. Pressing the button (or the
// right-click menu item, or Alt+Shift+F) opens the FinLit card: the meaning of a financial term, or a listed company's FinLit score.
// What it never does: read the page, the article around the selection, images, forms or anything else; send the selected words anywhere (the background worker looks the
// words up on the extension's own lists, and only a recognised company's symbol is ever requested); run inside text boxes; touch the host page's own elements. It adds one
// element to the page, with its look kept inside a shadow root.
(() => {
  if (window.top !== window || window.__finlitExtension) return;
  window.__finlitExtension = true;

  const MAX = 80, WORDS = 8;
  // LOGO-DATA:BEGIN (written by extension/make-icons.py; do not edit by hand)
  const LOGO = { light: "data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTI2OCIgaGVpZ2h0PSIzNzIiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyIgdmlld0JveD0iMCAtMTAgMTI2OCAzNzIiIHJvbGU9ImltZyIgYXJpYS1sYWJlbD0iRmluTGl0IFZlbnR1cmVzIj48cG9seWdvbiBmaWxsPSIjOEVEREI0IiBwb2ludHM9IjI0NS42LDkuNSAyNzkuMywyNDguOCA1NC41LDMzNS40Ii8+PHBvbHlnb24gZmlsbD0iIzJFOEI1RSIgcG9pbnRzPSIyNDUuNiw5LjUgNDMxLjcsMzM1LjMgMjc5LjMsMjQ4LjgiLz48cG9seWdvbiBmaWxsPSIjNTJBRjgwIiBwb2ludHM9IjU0LjUsMzM1LjQgMjc5LjMsMjQ4LjggNDMxLjcsMzM1LjMiLz48cGF0aCBmaWxsPSIjQzlBMjRFIiBkPSJNMTIxLjggMzU3LjdDMTA1LjEgMzU3IDg3LjggMzU0LjQgNzIuOCAzNTAuMUM2Mi41IDM0Ny4yIDUzLjYgMzQzLjggNDQgMzM5LjFDMjkuOCAzMzIuMiAxOC42IDMyNC4zIDguNiAzMTQuNEM0LjEgMzEwIDAuNSAzMDUuOSAwLjUgMzA1LjNDMC41IDMwNS4xIDEuMyAzMDQuNCAyLjMgMzAzLjZMNC4yIDMwMi4yTDcuOCAzMDUuNUM0NC40IDMzOC4zIDEwNC40IDM1MS40IDE2NS4zIDMzOS45QzE5Mi4zIDMzNC44IDIyMC45IDMyNC4yIDI0Mi41IDMxMS4zQzI5Mi40IDI4MS41IDMzNS44IDIzMSAzNjIuNyAxNzEuNEMzNjcuOSAxNjAuMSAzNzIuOSAxNDcuMyAzNzIuMyAxNDcuMUMzNzIuMSAxNDcgMzY3LjIgMTQ1LjUgMzYxLjYgMTQzLjdDMzU1LjkgMTQyIDM1MS4yIDE0MC4zIDM1MSAxNDAuMUMzNTAuOSAxMzkuOCAzNTAuNyAxMzkuNCAzNTAuNyAxMzkuMUMzNTAuNyAxMzguNSA0MDYuOSA4Mi4zIDQwNy40IDgyLjNDNDA3LjYgODIuMyA0MDggODIuNSA0MDguNCA4Mi43TDQwOSA4My4xTDQxMy42IDEyMS4zQzQxNi43IDE0Ny41IDQxOCAxNTkuNyA0MTcuOCAxNjAuMUM0MTcuNiAxNjAuNCA0MTcuMiAxNjAuNiA0MTYuOCAxNjAuN0M0MTYuNSAxNjAuOCA0MTEuMSAxNTkuMiA0MDQuOSAxNTcuM0MzOTguNiAxNTUuMyAzOTMuNCAxNTMuOCAzOTMuMyAxNTMuOUMzOTMuMiAxNTQuMSAzOTIuMyAxNTYuMiAzOTEuMyAxNTguN0MzNzEuNSAyMDkuNCAzNDMuOCAyNTMuMSAzMTAuOSAyODUuM0MyODggMzA3LjggMjY0LjIgMzI0IDIzNyAzMzUuNkMyMDUuNyAzNDkuMSAxNzMuOCAzNTYuNCAxNDAuNCAzNTcuN0MxMzEuNiAzNTguMSAxMzEuMiAzNTguMSAxMjEuOCAzNTcuN1oiLz48cGF0aCBmaWxsPSIjMEMyQTFGIiBkPSJNMTA3MC4xIDE3MUMxMDU5LjIgMTcwIDEwNTEuNiAxNjcgMTA0NS45IDE2MS41QzEwNDEuNSAxNTcuMiAxMDM4LjggMTUyIDEwMzcuMSAxNDQuNUwxMDM2LjUgMTQyTDEwMzYuNCAxMDUuOUwxMDM2LjMgNjkuN0wxMDI3LjcgNjkuN0wxMDE5IDY5LjdMMTAxOSA1Ni45TDEwMTkgNDRMMTAyNy43IDQ0TDEwMzYuMyA0NEwxMDM2LjMgMjkuMUwxMDM2LjMgMTQuMkwxMDUzLjEgMTQuM0wxMDcwIDE0LjRMMTA3MC4xIDI5LjJMMTA3MC4yIDQ0TDEwODEuOCA0NEwxMDkzLjUgNDRMMTA5My41IDU2LjlMMTA5My41IDY5LjdMMTA4MS44IDY5LjdMMTA3MC4xIDY5LjdMMTA3MC4yIDEwMy41TDEwNzAuMyAxMzcuM0wxMDcxLjEgMTM5QzEwNzMuMyAxNDMuOSAxMDc4LjUgMTQ1LjMgMTA4OC4yIDE0My43QzEwOTAuMiAxNDMuNCAxMDkxLjkgMTQzLjIgMTA5MiAxNDMuM0MxMDkyLjEgMTQzLjQgMTA5My4xIDE0OC42IDEwOTQuMyAxNTQuOUMxMDk1LjUgMTYxLjIgMTA5Ni42IDE2Ni44IDEwOTYuNyAxNjcuM0wxMDk2LjkgMTY4LjJMMTA5NS42IDE2OC41QzEwODguNiAxNzAuNSAxMDc2LjggMTcxLjcgMTA3MC4xIDE3MVpNNTIzLjMgODZMNTIzLjMgMi40TDU3OC4xIDIuNEw2MzIuOSAyLjRMNjMyLjkgMTYuNkw2MzIuOSAzMC44TDU5NS4yIDMwLjhMNTU3LjUgMzAuOEw1NTcuNSA1NC4yTDU1Ny41IDc3LjVMNTkxLjcgNzcuNUw2MjUuOCA3Ny41TDYyNS44IDkxLjRMNjI1LjggMTA1LjNMNTkxLjcgMTA1LjNMNTU3LjUgMTA1LjNMNTU3LjQgMTM3LjNMNTU3LjMgMTY5LjRMNTQwLjMgMTY5LjVMNTIzLjMgMTY5LjZMNTIzLjMgODZaTTY1Mi42IDEwNi44TDY1Mi42IDQ0TDY2OS4zIDQ0TDY4Ni4xIDQ0TDY4Ni4xIDEwNi44TDY4Ni4xIDE2OS42TDY2OS4zIDE2OS42TDY1Mi42IDE2OS42TDY1Mi42IDEwNi44Wk03MTAuMyAxNjkuM0M3MTAuMiAxNjkuMiA3MTAuMSAxNDEgNzEwLjEgMTA2LjZMNzEwLjEgNDRMNzI1LjkgNDRMNzQxLjggNDRMNzQyIDUyLjJDNzQyLjEgNTYuNyA3NDIuMiA2Mi41IDc0Mi4yIDY1LjFMNzQyLjIgNjkuOUw3NDQuMiA2NkM3NTAuNiA1My4yIDc1OS4yIDQ2LjIgNzcxLjggNDMuNEM3NzUuNyA0Mi42IDc4Ni45IDQyLjYgNzkxIDQzLjRDODA4IDQ2LjkgODE5LjQgNTguNyA4MjMuMSA3Ni43QzgyNC40IDgzIDgyNC41IDg4LjUgODI0LjQgMTI5LjhMODI0LjMgMTY5LjRMODA3LjYgMTY5LjRMNzkwLjggMTY5LjRMNzkwLjYgMTI5LjNMNzkwLjUgODkuMkw3ODkuOSA4Ny4zQzc4OC4xIDgxLjQgNzg1LjggNzcuOCA3ODIgNzQuOUM3NzcuOSA3MS44IDc3My4yIDcwLjYgNzY2LjYgNzAuOEM3NTUuOCA3MS4zIDc0OC4xIDc3LjMgNzQ0LjkgODcuN0w3NDQuMSA5MC4yTDc0My45IDEyOS44TDc0My44IDE2OS40TDcyNy4yIDE2OS41QzcxOCAxNjkuNSA3MTAuNCAxNjkuNSA3MTAuMyAxNjkuM1pNODQ5LjQgMTY5LjNDODQ5LjMgMTY5LjIgODQ5LjIgMTMxLjYgODQ5LjIgODUuOEw4NDkuMiAyLjRMODY2LjMgMi40TDg4My40IDIuNEw4ODMuNCA3MS44TDg4My40IDE0MS4xTDkxOS40IDE0MS4xTDk1NS40IDE0MS4xTDk1NS40IDE1NS40TDk1NS40IDE2OS42TDkwMi41IDE2OS42Qzg3My40IDE2OS42IDg0OS41IDE2OS41IDg0OS40IDE2OS4zWk05NzMuNyAxMDYuOEw5NzMuNyA0NEw5OTAuNSA0NEwxMDA3LjIgNDRMMTAwNy4yIDEwNi44TDEwMDcuMiAxNjkuNkw5OTAuNSAxNjkuNkw5NzMuNyAxNjkuNkw5NzMuNyAxMDYuOFpNNjY0LjUgMjcuMUM2NjEgMjYuMiA2NTguOSAyNC45IDY1Ni4xIDIyLjJDNjUyLjEgMTguMiA2NTAuNSAxMy41IDY1MS4yIDguMUM2NTIuMiAxLjMgNjU4LTQuOCA2NjUtNi4yQzY3MS43LTcuNiA2NzguMS01LjkgNjgyLjctMS40QzY4Ni4yIDIuMSA2ODcuNyA1LjcgNjg3LjggMTAuNkM2ODcuOCAyMS45IDY3Ni4yIDMwLjIgNjY0LjUgMjcuMVpNOTg2IDI3LjNDOTgxLjEgMjYuMiA5NzYuMSAyMi4zIDk3My44IDE3LjhDOTY3LjkgNS44IDk3Ny45LTcuNyA5OTItNi42Qzk5Ny40LTYuMiAxMDAyLjQtMy41IDEwMDUuNiAwLjZDMTAxMC41IDcuMiAxMDA5LjkgMTYuMyAxMDA0IDIyLjJDOTk5LjMgMjYuOCA5OTIuNiAyOC43IDk4NiAyNy4zWiIvPjxwYXRoIGZpbGw9IiMyRThCNUUiIGQ9Ik02ODMuNCAzNTYuM0M2NzEuNyAzNTUuMiA2NjEuOCAzNTAuMyA2NTQuNyAzNDIuMUM2NDYuOCAzMzMgNjQyLjggMzIwLjcgNjQyLjggMzA1LjhDNjQyLjggMjg5LjQgNjQ3LjcgMjc1LjkgNjU3LjEgMjY2LjVDNjY1LjMgMjU4LjMgNjc0LjcgMjU0LjUgNjg3LjEgMjU0LjVDNzA2LjYgMjU0LjUgNzIxLjIgMjY0LjggNzI3LjIgMjgyLjdDNzI5LjIgMjg4LjkgNzI5LjkgMjkzLjQgNzMwLjMgMzAzLjdMNzMwLjUgMzEwLjNMNjk0LjcgMzEwLjNMNjU5IDMxMC4zTDY1OSAzMTIuMUM2NTkgMzE3IDY2MS4xIDMyNC42IDY2My44IDMyOS4xQzY2NS42IDMzMi4yIDY3MCAzMzYuNiA2NzMgMzM4LjRDNjgzLjUgMzQ0LjUgNjk5LjEgMzQzLjYgNzA3LjIgMzM2LjNDNzA5LjMgMzM0LjUgNzEyLjEgMzMwLjQgNzEyLjggMzI4LjRDNzEzLjEgMzI3LjYgNzEzLjQgMzI3LjMgNzEzLjggMzI3LjRDNzE0LjEgMzI3LjUgNzE3LjQgMzI4LjQgNzIxLjIgMzI5LjVDNzI1IDMzMC41IDcyOC4zIDMzMS40IDcyOC40IDMzMS41QzcyOC44IDMzMS43IDcyNy4yIDMzNS41IDcyNS42IDMzOC4zQzcyNCAzNDEuMSA3MjEuNSAzNDQuMSA3MTguNyAzNDYuNkM3MTAuMSAzNTQuMSA2OTcuMiAzNTcuNyA2ODMuNCAzNTYuM1pNMTEyMyAzNTYuM0MxMTA3LjYgMzU0LjggMTA5NS4zIDM0Ni43IDEwODguNSAzMzMuNEMxMDg2LjMgMzI5LjEgMTA4NS4yIDMyNi40IDEwODQuMiAzMjJDMTA4Mi40IDMxNC43IDEwODEuOSAzMDUuMiAxMDgyLjggMjk3LjFDMTA4NC4zIDI4NC40IDEwODguOSAyNzQuMiAxMDk2LjcgMjY2LjVDMTEwNC45IDI1OC4zIDExMTQuMyAyNTQuNSAxMTI2LjcgMjU0LjVDMTE0Ni4yIDI1NC41IDExNjAuOCAyNjQuOCAxMTY2LjggMjgyLjdDMTE2OC44IDI4OC45IDExNjkuNSAyOTMuNCAxMTY5LjggMzAzLjdMMTE3MC4xIDMxMC4zTDExMzQuMyAzMTAuM0wxMDk4LjYgMzEwLjNMMTA5OC42IDMxMi4yQzEwOTguNiAzMTQuOCAxMDk5LjUgMzE5LjUgMTEwMC43IDMyMy4xQzExMDQuOCAzMzUuNyAxMTE2LjMgMzQzLjEgMTEzMC40IDM0Mi40QzExMzcuMiAzNDIgMTE0Mi43IDMzOS45IDExNDYuOCAzMzYuM0MxMTQ4LjkgMzM0LjUgMTE1MS43IDMzMC40IDExNTIuNCAzMjguNEMxMTUyLjcgMzI3LjYgMTE1Mi45IDMyNy4zIDExNTMuMyAzMjcuNEMxMTUzLjYgMzI3LjUgMTE1NyAzMjguNCAxMTYwLjggMzI5LjVDMTE2NC42IDMzMC41IDExNjcuOCAzMzEuNCAxMTY4IDMzMS41QzExNjguMyAzMzEuNyAxMTY2LjggMzM1LjUgMTE2NS4yIDMzOC4zQzExNjMuNiAzNDEuMSAxMTYxLjEgMzQ0LjEgMTE1OC4yIDM0Ni42QzExNDkuNiAzNTQuMSAxMTM2LjggMzU3LjcgMTEyMyAzNTYuM1pNMTIxOS43IDM1Ni4zQzEyMDUuMSAzNTUgMTE5NCAzNDguMSAxMTg5LjUgMzM3LjNDMTE4OCAzMzMuNyAxMTg3LjIgMzMwLjYgMTE4Ny43IDMzMC41QzExODguNSAzMzAuMiAxMjAyLjIgMzI2LjkgMTIwMi4zIDMyN0MxMjAyLjMgMzI3LjEgMTIwMi45IDMyOC4zIDEyMDMuNCAzMjkuOEMxMjA1LjcgMzM1LjggMTIxMC4zIDMzOS44IDEyMTcgMzQxLjdMMTIxOS4yIDM0Mi4zTDEyMjUuNSAzNDIuM0MxMjMyLjYgMzQyLjMgMTIzNC4zIDM0MiAxMjM4LjkgMzM5LjhDMTI0Mi4zIDMzOC4xIDEyNDUuMiAzMzUuMyAxMjQ2LjYgMzMyLjVMMTI0Ny42IDMzMC41TDEyNDcuNiAzMjcuNkwxMjQ3LjYgMzI0LjdMMTI0Ni41IDMyMi40QzEyNDQuOSAzMTkuMiAxMjQyLjMgMzE3LjEgMTIzNy43IDMxNS40QzEyMzYuNyAzMTUgMTIzMiAzMTMuOCAxMjI3LjMgMzEyLjdDMTIxMi4xIDMwOS4xIDEyMDkuNCAzMDguMiAxMjA0LjggMzA1LjlDMTE5Ny43IDMwMi40IDExOTIuNyAyOTYuNSAxMTkxLjEgMjkwQzExODggMjc3LjIgMTE5My45IDI2NS4yIDEyMDYuNCAyNTguOUMxMjEyLjQgMjU1LjkgMTIxNy4xIDI1NC45IDEyMjUuMSAyNTQuNkMxMjM0LjEgMjU0LjMgMTIzOS40IDI1NS4yIDEyNDUuMyAyNThDMTI1MS4yIDI2MC44IDEyNTUuMyAyNjQuNSAxMjU4LjYgMjY5LjhDMTI2MC4zIDI3Mi42IDEyNjIuNiAyNzcuNyAxMjYyLjIgMjc4LjFDMTI2Mi4xIDI3OC4yIDEyNTguOSAyNzkuMSAxMjU1LjEgMjgwLjFMMTI0OC4xIDI4MS45TDEyNDcuMiAyODAuMUMxMjQ0IDI3My42IDEyMzkuNCAyNjkuOCAxMjMzLjIgMjY4LjVDMTIyOS42IDI2Ny43IDEyMjEuOCAyNjggMTIxOC41IDI2OUMxMjEzLjQgMjcwLjcgMTIwOSAyNzQgMTIwNy40IDI3Ny40TDEyMDYuNyAyNzlMMTIwNi43IDI4Mi40TDEyMDYuNyAyODUuOEwxMjA3LjUgMjg3LjNDMTIwOS4yIDI5MC41IDEyMTIuMyAyOTIuOSAxMjE3LjMgMjk0LjdDMTIxOC41IDI5NS4xIDEyMjQuNSAyOTYuNyAxMjMwLjUgMjk4LjJDMTIzNi42IDI5OS42IDEyNDIuOSAzMDEuMyAxMjQ0LjYgMzAxLjlDMTI1Ni45IDMwNi4yIDEyNjMuNCAzMTMuOCAxMjY0LjMgMzI0LjhDMTI2NC43IDMzMC4xIDEyNjMgMzM2LjYgMTI2MC4yIDM0MUMxMjU4LjUgMzQzLjUgMTI1NC4zIDM0Ny43IDEyNTEuOCAzNDkuM0MxMjQzLjIgMzU1IDEyMzIuMSAzNTcuNSAxMjE5LjcgMzU2LjNaTTg4MS40IDM1NS4yQzg3MC41IDM1My4yIDg2My42IDM0Ni44IDg2MS42IDMzNi43TDg2MSAzMzQuMUw4NjEgMzAxLjdMODYxIDI2OS40TDg1My42IDI2OS40TDg0Ni4xIDI2OS40TDg0Ni4xIDI2Mi41TDg0Ni4xIDI1NS41TDg1My42IDI1NS41TDg2MSAyNTUuNUw4NjEgMjQzLjhMODYxIDIzMi4yTDg2OSAyMzIuMkw4NzYuOSAyMzIuMkw4NzYuOSAyNDMuOEw4NzYuOSAyNTUuNUw4ODcuMSAyNTUuNUw4OTcuMiAyNTUuNUw4OTcuMSAyNjIuNEw4OTcuMSAyNjkuMkw4ODcgMjY5LjNMODc2LjkgMjY5LjRMODc3IDMwMS42TDg3Ny4xIDMzMy45TDg3Ny43IDMzNS40Qzg3OC42IDMzNy43IDg4MC4zIDMzOS42IDg4Mi40IDM0MC41Qzg4NC44IDM0MS41IDg4OS41IDM0MS43IDg5My41IDM0MUM4OTUuMSAzNDAuNyA4OTYuNSAzNDAuNiA4OTYuNiAzNDAuN0M4OTYuNyAzNDAuOSA4OTcuNCAzNDMuNyA4OTguMiAzNDcuMUM4OTkgMzUwLjQgODk5LjggMzUzLjMgODk5LjggMzUzLjZDOTAwIDM1NC4xIDg5Ny4zIDM1NC45IDg5My43IDM1NS4zQzg5MC4yIDM1NS44IDg4NC40IDM1NS43IDg4MS40IDM1NS4yWk05NDUuMyAzNTUuNUM5MzUuNCAzNTQgOTI4LjkgMzUwLjYgOTI0LjEgMzQ0LjNDOTIwLjcgMzM5LjkgOTE4LjcgMzM1LjEgOTE3LjMgMzI4LjNMOTE2LjcgMzI1LjRMOTE2LjYgMjkwLjVMOTE2LjUgMjU1LjVMOTI0LjQgMjU1LjVMOTMyLjQgMjU1LjVMOTMyLjUgMjg4LjlMOTMyLjYgMzIyLjRMOTMzLjQgMzI1LjFDOTM1LjggMzM0IDk0MS43IDMzOS41IDk1MC40IDM0MUM5NTkuNSAzNDIuNiA5NjguNiAzMzkuNCA5NzQgMzMyLjhDOTc1LjggMzMwLjcgOTc3LjkgMzI2LjUgOTc4LjkgMzIzTDk3OS42IDMyMC4zTDk3OS43IDI4Ny45TDk3OS44IDI1NS41TDk4Ny44IDI1NS41TDk5NS43IDI1NS41TDk5NS43IDMwNC45TDk5NS43IDM1NC4zTDk4OC4xIDM1NC4zTDk4MC41IDM1NC4zTDk4MC40IDM0NS4zTDk4MC4zIDMzNi4yTDk3OS4yIDMzOC40Qzk3Ny4yIDM0Mi4xIDk3NS43IDM0NC4yIDk3Mi45IDM0Ny4xQzk2OC42IDM1MS4zIDk2My4yIDM1NCA5NTYuMyAzNTUuMkM5NTMuNiAzNTUuNiA5NDcuNSAzNTUuOCA5NDUuMyAzNTUuNVpNNTcxLjQgMzUzLjVDNTcxLjIgMzUzIDU2MC40IDMyMy42IDU0Ny4zIDI4OC4xQzUzNC4yIDI1Mi42IDUyMy41IDIyMy40IDUyMy40IDIyMy4xQzUyMy4zIDIyMi44IDUyNSAyMjIuNyA1MzIuMSAyMjIuOEw1NDEgMjIyLjlMNTU0LjEgMjU5LjhDNTcxLjEgMzA3LjQgNTc1LjUgMzIwLjQgNTgwLjMgMzM3LjJDNTgwLjkgMzM5IDU4MS40IDM0MC4zIDU4MS41IDM0MC4yQzU4MS42IDM0MC4xIDU4Mi42IDMzNyA1ODMuNyAzMzMuNEM1ODcuNSAzMjAuMyA1OTIuNiAzMDQuOCA2MDYuNyAyNjQuMkM2MTQuNiAyNDEuNSA2MjEuMSAyMjIuOSA2MjEuMiAyMjIuOEM2MjEuMyAyMjIuNyA2MjUuMyAyMjIuNyA2MzAuMSAyMjIuOEw2MzguOSAyMjIuOUw2MTUgMjg4LjZMNTkxLjIgMzU0LjNMNTgxLjQgMzU0LjNMNTcxLjcgMzU0LjNMNTcxLjQgMzUzLjVaTTc1Mi4xIDMwNC45TDc1Mi4xIDI1NS41TDc1OS44IDI1NS42TDc2Ny41IDI1NS43TDc2Ny41IDI2NC42TDc2Ny42IDI3My41TDc2OC45IDI3MS4yQzc3My4xIDI2My4yIDc3OS41IDI1OCA3ODguMSAyNTUuNkw3OTEuNSAyNTQuN0w3OTcuOSAyNTQuN0w4MDQuMyAyNTQuN0w4MDcuMyAyNTUuNEM4MTAuNiAyNTYuMyA4MTUuMSAyNTguMiA4MTcuNiAyNjBDODI0LjIgMjY0LjUgODI4LjUgMjcxLjcgODMwLjQgMjgxLjZMODMxIDI4NC41TDgzMS4xIDMxOS40TDgzMS4zIDM1NC4zTDgyMy4zIDM1NC4zTDgxNS4zIDM1NC4zTDgxNS4zIDMyMi41QzgxNS4zIDMwMS42IDgxNS4yIDI4OS45IDgxNSAyODguMUM4MTQuMiAyODIuMyA4MTEuNSAyNzYuOCA4MDggMjczLjhDODAzLjkgMjcwLjMgNzk4IDI2OC41IDc5MS42IDI2OC44Qzc4Ny4yIDI2OS4xIDc4NC45IDI2OS43IDc4MC45IDI3MS42Qzc3NC44IDI3NC42IDc3MC42IDI4MC4yIDc2OC43IDI4Ny45TDc2OC4yIDI5MC4yTDc2OCAzMjIuM0w3NjcuOSAzNTQuM0w3NjAgMzU0LjNMNzUyLjEgMzU0LjNMNzUyLjEgMzA0LjlaTTEwMjIuOCAzMDQuOUwxMDIyLjggMjU1LjVMMTAzMC41IDI1NS42TDEwMzguMiAyNTUuN0wxMDM4LjMgMjYzLjJDMTAzOC4zIDI2OSAxMDM4LjQgMjcwLjcgMTAzOC44IDI3MC43QzEwMzkgMjcwLjcgMTAzOS44IDI2OS42IDEwNDAuNCAyNjguM0MxMDQyLjggMjYzLjYgMTA0Ni42IDI1OS45IDEwNTEuOSAyNTcuMkMxMDU2LjcgMjU0LjggMTA2My4xIDI1My44IDEwNjkuOSAyNTQuM0wxMDcyLjkgMjU0LjZMMTA3Mi45IDI2Mi41TDEwNzIuOSAyNzAuNEwxMDcwLjkgMjcwLjJDMTA2OS44IDI3MCAxMDY2LjQgMjY5LjkgMTA2My4yIDI2OS45TDEwNTcuNSAyNjkuOUwxMDU0LjUgMjcxQzEwNTAuNCAyNzIuNCAxMDQ4LjEgMjczLjkgMTA0NS4xIDI3Ni45QzEwNDIuNCAyNzkuNiAxMDQwLjYgMjgyLjUgMTAzOS40IDI4Ni4zTDEwMzguOSAyODguMkwxMDM4LjggMzIxLjNMMTAzOC43IDM1NC4zTDEwMzAuNyAzNTQuM0wxMDIyLjggMzU0LjNMMTAyMi44IDMwNC45Wk03MTMuNyAyOTQuOUM3MTMuMyAyOTAuMyA3MTEuMyAyODQuMiA3MDkgMjgwLjNDNzA3LjQgMjc3LjUgNzAyLjkgMjczLjEgNzAwLjMgMjcxLjdDNjk0LjYgMjY4LjYgNjg2LjIgMjY3LjcgNjc5LjEgMjY5LjZDNjczLjQgMjcxLjEgNjY3LjEgMjc1LjkgNjYzLjggMjgxLjRDNjYxLjMgMjg1LjYgNjU5IDI5Mi4zIDY1OSAyOTUuOUw2NTkgMjk3LjFMNjg2LjUgMjk3LjFMNzEzLjkgMjk3LjFMNzEzLjcgMjk0LjlaTTExNTMuMyAyOTQuOUMxMTUyLjkgMjkwLjMgMTE1MC45IDI4NC4yIDExNDguNiAyODAuM0MxMTQ3IDI3Ny41IDExNDIuNSAyNzMuMSAxMTM5LjkgMjcxLjdDMTEzNC4yIDI2OC42IDExMjUuNyAyNjcuNyAxMTE4LjcgMjY5LjZDMTExMyAyNzEuMSAxMTA2LjYgMjc1LjkgMTEwMy40IDI4MS40QzExMDAuOCAyODUuNiAxMDk4LjYgMjkyLjMgMTA5OC42IDI5NS45TDEwOTguNiAyOTcuMUwxMTI2IDI5Ny4xTDExNTMuNSAyOTcuMUwxMTUzLjMgMjk0LjlaIi8+PC9zdmc+Cg==", dark: "data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTI2OCIgaGVpZ2h0PSIzNzIiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyIgdmlld0JveD0iMCAtMTAgMTI2OCAzNzIiIHJvbGU9ImltZyIgYXJpYS1sYWJlbD0iRmluTGl0IFZlbnR1cmVzIj48cG9seWdvbiBmaWxsPSIjOEVEREI0IiBwb2ludHM9IjI0NS42LDkuNSAyNzkuMywyNDguOCA1NC41LDMzNS40Ii8+PHBvbHlnb24gZmlsbD0iIzJFOEI1RSIgcG9pbnRzPSIyNDUuNiw5LjUgNDMxLjcsMzM1LjMgMjc5LjMsMjQ4LjgiLz48cG9seWdvbiBmaWxsPSIjNTJBRjgwIiBwb2ludHM9IjU0LjUsMzM1LjQgMjc5LjMsMjQ4LjggNDMxLjcsMzM1LjMiLz48cGF0aCBmaWxsPSIjRDRCMjZBIiBkPSJNMTIxLjggMzU3LjdDMTA1LjEgMzU3IDg3LjggMzU0LjQgNzIuOCAzNTAuMUM2Mi41IDM0Ny4yIDUzLjYgMzQzLjggNDQgMzM5LjFDMjkuOCAzMzIuMiAxOC42IDMyNC4zIDguNiAzMTQuNEM0LjEgMzEwIDAuNSAzMDUuOSAwLjUgMzA1LjNDMC41IDMwNS4xIDEuMyAzMDQuNCAyLjMgMzAzLjZMNC4yIDMwMi4yTDcuOCAzMDUuNUM0NC40IDMzOC4zIDEwNC40IDM1MS40IDE2NS4zIDMzOS45QzE5Mi4zIDMzNC44IDIyMC45IDMyNC4yIDI0Mi41IDMxMS4zQzI5Mi40IDI4MS41IDMzNS44IDIzMSAzNjIuNyAxNzEuNEMzNjcuOSAxNjAuMSAzNzIuOSAxNDcuMyAzNzIuMyAxNDcuMUMzNzIuMSAxNDcgMzY3LjIgMTQ1LjUgMzYxLjYgMTQzLjdDMzU1LjkgMTQyIDM1MS4yIDE0MC4zIDM1MSAxNDAuMUMzNTAuOSAxMzkuOCAzNTAuNyAxMzkuNCAzNTAuNyAxMzkuMUMzNTAuNyAxMzguNSA0MDYuOSA4Mi4zIDQwNy40IDgyLjNDNDA3LjYgODIuMyA0MDggODIuNSA0MDguNCA4Mi43TDQwOSA4My4xTDQxMy42IDEyMS4zQzQxNi43IDE0Ny41IDQxOCAxNTkuNyA0MTcuOCAxNjAuMUM0MTcuNiAxNjAuNCA0MTcuMiAxNjAuNiA0MTYuOCAxNjAuN0M0MTYuNSAxNjAuOCA0MTEuMSAxNTkuMiA0MDQuOSAxNTcuM0MzOTguNiAxNTUuMyAzOTMuNCAxNTMuOCAzOTMuMyAxNTMuOUMzOTMuMiAxNTQuMSAzOTIuMyAxNTYuMiAzOTEuMyAxNTguN0MzNzEuNSAyMDkuNCAzNDMuOCAyNTMuMSAzMTAuOSAyODUuM0MyODggMzA3LjggMjY0LjIgMzI0IDIzNyAzMzUuNkMyMDUuNyAzNDkuMSAxNzMuOCAzNTYuNCAxNDAuNCAzNTcuN0MxMzEuNiAzNTguMSAxMzEuMiAzNTguMSAxMjEuOCAzNTcuN1oiLz48cGF0aCBmaWxsPSIjRjNFRkU0IiBkPSJNMTA3MC4xIDE3MUMxMDU5LjIgMTcwIDEwNTEuNiAxNjcgMTA0NS45IDE2MS41QzEwNDEuNSAxNTcuMiAxMDM4LjggMTUyIDEwMzcuMSAxNDQuNUwxMDM2LjUgMTQyTDEwMzYuNCAxMDUuOUwxMDM2LjMgNjkuN0wxMDI3LjcgNjkuN0wxMDE5IDY5LjdMMTAxOSA1Ni45TDEwMTkgNDRMMTAyNy43IDQ0TDEwMzYuMyA0NEwxMDM2LjMgMjkuMUwxMDM2LjMgMTQuMkwxMDUzLjEgMTQuM0wxMDcwIDE0LjRMMTA3MC4xIDI5LjJMMTA3MC4yIDQ0TDEwODEuOCA0NEwxMDkzLjUgNDRMMTA5My41IDU2LjlMMTA5My41IDY5LjdMMTA4MS44IDY5LjdMMTA3MC4xIDY5LjdMMTA3MC4yIDEwMy41TDEwNzAuMyAxMzcuM0wxMDcxLjEgMTM5QzEwNzMuMyAxNDMuOSAxMDc4LjUgMTQ1LjMgMTA4OC4yIDE0My43QzEwOTAuMiAxNDMuNCAxMDkxLjkgMTQzLjIgMTA5MiAxNDMuM0MxMDkyLjEgMTQzLjQgMTA5My4xIDE0OC42IDEwOTQuMyAxNTQuOUMxMDk1LjUgMTYxLjIgMTA5Ni42IDE2Ni44IDEwOTYuNyAxNjcuM0wxMDk2LjkgMTY4LjJMMTA5NS42IDE2OC41QzEwODguNiAxNzAuNSAxMDc2LjggMTcxLjcgMTA3MC4xIDE3MVpNNTIzLjMgODZMNTIzLjMgMi40TDU3OC4xIDIuNEw2MzIuOSAyLjRMNjMyLjkgMTYuNkw2MzIuOSAzMC44TDU5NS4yIDMwLjhMNTU3LjUgMzAuOEw1NTcuNSA1NC4yTDU1Ny41IDc3LjVMNTkxLjcgNzcuNUw2MjUuOCA3Ny41TDYyNS44IDkxLjRMNjI1LjggMTA1LjNMNTkxLjcgMTA1LjNMNTU3LjUgMTA1LjNMNTU3LjQgMTM3LjNMNTU3LjMgMTY5LjRMNTQwLjMgMTY5LjVMNTIzLjMgMTY5LjZMNTIzLjMgODZaTTY1Mi42IDEwNi44TDY1Mi42IDQ0TDY2OS4zIDQ0TDY4Ni4xIDQ0TDY4Ni4xIDEwNi44TDY4Ni4xIDE2OS42TDY2OS4zIDE2OS42TDY1Mi42IDE2OS42TDY1Mi42IDEwNi44Wk03MTAuMyAxNjkuM0M3MTAuMiAxNjkuMiA3MTAuMSAxNDEgNzEwLjEgMTA2LjZMNzEwLjEgNDRMNzI1LjkgNDRMNzQxLjggNDRMNzQyIDUyLjJDNzQyLjEgNTYuNyA3NDIuMiA2Mi41IDc0Mi4yIDY1LjFMNzQyLjIgNjkuOUw3NDQuMiA2NkM3NTAuNiA1My4yIDc1OS4yIDQ2LjIgNzcxLjggNDMuNEM3NzUuNyA0Mi42IDc4Ni45IDQyLjYgNzkxIDQzLjRDODA4IDQ2LjkgODE5LjQgNTguNyA4MjMuMSA3Ni43QzgyNC40IDgzIDgyNC41IDg4LjUgODI0LjQgMTI5LjhMODI0LjMgMTY5LjRMODA3LjYgMTY5LjRMNzkwLjggMTY5LjRMNzkwLjYgMTI5LjNMNzkwLjUgODkuMkw3ODkuOSA4Ny4zQzc4OC4xIDgxLjQgNzg1LjggNzcuOCA3ODIgNzQuOUM3NzcuOSA3MS44IDc3My4yIDcwLjYgNzY2LjYgNzAuOEM3NTUuOCA3MS4zIDc0OC4xIDc3LjMgNzQ0LjkgODcuN0w3NDQuMSA5MC4yTDc0My45IDEyOS44TDc0My44IDE2OS40TDcyNy4yIDE2OS41QzcxOCAxNjkuNSA3MTAuNCAxNjkuNSA3MTAuMyAxNjkuM1pNODQ5LjQgMTY5LjNDODQ5LjMgMTY5LjIgODQ5LjIgMTMxLjYgODQ5LjIgODUuOEw4NDkuMiAyLjRMODY2LjMgMi40TDg4My40IDIuNEw4ODMuNCA3MS44TDg4My40IDE0MS4xTDkxOS40IDE0MS4xTDk1NS40IDE0MS4xTDk1NS40IDE1NS40TDk1NS40IDE2OS42TDkwMi41IDE2OS42Qzg3My40IDE2OS42IDg0OS41IDE2OS41IDg0OS40IDE2OS4zWk05NzMuNyAxMDYuOEw5NzMuNyA0NEw5OTAuNSA0NEwxMDA3LjIgNDRMMTAwNy4yIDEwNi44TDEwMDcuMiAxNjkuNkw5OTAuNSAxNjkuNkw5NzMuNyAxNjkuNkw5NzMuNyAxMDYuOFpNNjY0LjUgMjcuMUM2NjEgMjYuMiA2NTguOSAyNC45IDY1Ni4xIDIyLjJDNjUyLjEgMTguMiA2NTAuNSAxMy41IDY1MS4yIDguMUM2NTIuMiAxLjMgNjU4LTQuOCA2NjUtNi4yQzY3MS43LTcuNiA2NzguMS01LjkgNjgyLjctMS40QzY4Ni4yIDIuMSA2ODcuNyA1LjcgNjg3LjggMTAuNkM2ODcuOCAyMS45IDY3Ni4yIDMwLjIgNjY0LjUgMjcuMVpNOTg2IDI3LjNDOTgxLjEgMjYuMiA5NzYuMSAyMi4zIDk3My44IDE3LjhDOTY3LjkgNS44IDk3Ny45LTcuNyA5OTItNi42Qzk5Ny40LTYuMiAxMDAyLjQtMy41IDEwMDUuNiAwLjZDMTAxMC41IDcuMiAxMDA5LjkgMTYuMyAxMDA0IDIyLjJDOTk5LjMgMjYuOCA5OTIuNiAyOC43IDk4NiAyNy4zWiIvPjxwYXRoIGZpbGw9IiM4RUREQjQiIGQ9Ik02ODMuNCAzNTYuM0M2NzEuNyAzNTUuMiA2NjEuOCAzNTAuMyA2NTQuNyAzNDIuMUM2NDYuOCAzMzMgNjQyLjggMzIwLjcgNjQyLjggMzA1LjhDNjQyLjggMjg5LjQgNjQ3LjcgMjc1LjkgNjU3LjEgMjY2LjVDNjY1LjMgMjU4LjMgNjc0LjcgMjU0LjUgNjg3LjEgMjU0LjVDNzA2LjYgMjU0LjUgNzIxLjIgMjY0LjggNzI3LjIgMjgyLjdDNzI5LjIgMjg4LjkgNzI5LjkgMjkzLjQgNzMwLjMgMzAzLjdMNzMwLjUgMzEwLjNMNjk0LjcgMzEwLjNMNjU5IDMxMC4zTDY1OSAzMTIuMUM2NTkgMzE3IDY2MS4xIDMyNC42IDY2My44IDMyOS4xQzY2NS42IDMzMi4yIDY3MCAzMzYuNiA2NzMgMzM4LjRDNjgzLjUgMzQ0LjUgNjk5LjEgMzQzLjYgNzA3LjIgMzM2LjNDNzA5LjMgMzM0LjUgNzEyLjEgMzMwLjQgNzEyLjggMzI4LjRDNzEzLjEgMzI3LjYgNzEzLjQgMzI3LjMgNzEzLjggMzI3LjRDNzE0LjEgMzI3LjUgNzE3LjQgMzI4LjQgNzIxLjIgMzI5LjVDNzI1IDMzMC41IDcyOC4zIDMzMS40IDcyOC40IDMzMS41QzcyOC44IDMzMS43IDcyNy4yIDMzNS41IDcyNS42IDMzOC4zQzcyNCAzNDEuMSA3MjEuNSAzNDQuMSA3MTguNyAzNDYuNkM3MTAuMSAzNTQuMSA2OTcuMiAzNTcuNyA2ODMuNCAzNTYuM1pNMTEyMyAzNTYuM0MxMTA3LjYgMzU0LjggMTA5NS4zIDM0Ni43IDEwODguNSAzMzMuNEMxMDg2LjMgMzI5LjEgMTA4NS4yIDMyNi40IDEwODQuMiAzMjJDMTA4Mi40IDMxNC43IDEwODEuOSAzMDUuMiAxMDgyLjggMjk3LjFDMTA4NC4zIDI4NC40IDEwODguOSAyNzQuMiAxMDk2LjcgMjY2LjVDMTEwNC45IDI1OC4zIDExMTQuMyAyNTQuNSAxMTI2LjcgMjU0LjVDMTE0Ni4yIDI1NC41IDExNjAuOCAyNjQuOCAxMTY2LjggMjgyLjdDMTE2OC44IDI4OC45IDExNjkuNSAyOTMuNCAxMTY5LjggMzAzLjdMMTE3MC4xIDMxMC4zTDExMzQuMyAzMTAuM0wxMDk4LjYgMzEwLjNMMTA5OC42IDMxMi4yQzEwOTguNiAzMTQuOCAxMDk5LjUgMzE5LjUgMTEwMC43IDMyMy4xQzExMDQuOCAzMzUuNyAxMTE2LjMgMzQzLjEgMTEzMC40IDM0Mi40QzExMzcuMiAzNDIgMTE0Mi43IDMzOS45IDExNDYuOCAzMzYuM0MxMTQ4LjkgMzM0LjUgMTE1MS43IDMzMC40IDExNTIuNCAzMjguNEMxMTUyLjcgMzI3LjYgMTE1Mi45IDMyNy4zIDExNTMuMyAzMjcuNEMxMTUzLjYgMzI3LjUgMTE1NyAzMjguNCAxMTYwLjggMzI5LjVDMTE2NC42IDMzMC41IDExNjcuOCAzMzEuNCAxMTY4IDMzMS41QzExNjguMyAzMzEuNyAxMTY2LjggMzM1LjUgMTE2NS4yIDMzOC4zQzExNjMuNiAzNDEuMSAxMTYxLjEgMzQ0LjEgMTE1OC4yIDM0Ni42QzExNDkuNiAzNTQuMSAxMTM2LjggMzU3LjcgMTEyMyAzNTYuM1pNMTIxOS43IDM1Ni4zQzEyMDUuMSAzNTUgMTE5NCAzNDguMSAxMTg5LjUgMzM3LjNDMTE4OCAzMzMuNyAxMTg3LjIgMzMwLjYgMTE4Ny43IDMzMC41QzExODguNSAzMzAuMiAxMjAyLjIgMzI2LjkgMTIwMi4zIDMyN0MxMjAyLjMgMzI3LjEgMTIwMi45IDMyOC4zIDEyMDMuNCAzMjkuOEMxMjA1LjcgMzM1LjggMTIxMC4zIDMzOS44IDEyMTcgMzQxLjdMMTIxOS4yIDM0Mi4zTDEyMjUuNSAzNDIuM0MxMjMyLjYgMzQyLjMgMTIzNC4zIDM0MiAxMjM4LjkgMzM5LjhDMTI0Mi4zIDMzOC4xIDEyNDUuMiAzMzUuMyAxMjQ2LjYgMzMyLjVMMTI0Ny42IDMzMC41TDEyNDcuNiAzMjcuNkwxMjQ3LjYgMzI0LjdMMTI0Ni41IDMyMi40QzEyNDQuOSAzMTkuMiAxMjQyLjMgMzE3LjEgMTIzNy43IDMxNS40QzEyMzYuNyAzMTUgMTIzMiAzMTMuOCAxMjI3LjMgMzEyLjdDMTIxMi4xIDMwOS4xIDEyMDkuNCAzMDguMiAxMjA0LjggMzA1LjlDMTE5Ny43IDMwMi40IDExOTIuNyAyOTYuNSAxMTkxLjEgMjkwQzExODggMjc3LjIgMTE5My45IDI2NS4yIDEyMDYuNCAyNTguOUMxMjEyLjQgMjU1LjkgMTIxNy4xIDI1NC45IDEyMjUuMSAyNTQuNkMxMjM0LjEgMjU0LjMgMTIzOS40IDI1NS4yIDEyNDUuMyAyNThDMTI1MS4yIDI2MC44IDEyNTUuMyAyNjQuNSAxMjU4LjYgMjY5LjhDMTI2MC4zIDI3Mi42IDEyNjIuNiAyNzcuNyAxMjYyLjIgMjc4LjFDMTI2Mi4xIDI3OC4yIDEyNTguOSAyNzkuMSAxMjU1LjEgMjgwLjFMMTI0OC4xIDI4MS45TDEyNDcuMiAyODAuMUMxMjQ0IDI3My42IDEyMzkuNCAyNjkuOCAxMjMzLjIgMjY4LjVDMTIyOS42IDI2Ny43IDEyMjEuOCAyNjggMTIxOC41IDI2OUMxMjEzLjQgMjcwLjcgMTIwOSAyNzQgMTIwNy40IDI3Ny40TDEyMDYuNyAyNzlMMTIwNi43IDI4Mi40TDEyMDYuNyAyODUuOEwxMjA3LjUgMjg3LjNDMTIwOS4yIDI5MC41IDEyMTIuMyAyOTIuOSAxMjE3LjMgMjk0LjdDMTIxOC41IDI5NS4xIDEyMjQuNSAyOTYuNyAxMjMwLjUgMjk4LjJDMTIzNi42IDI5OS42IDEyNDIuOSAzMDEuMyAxMjQ0LjYgMzAxLjlDMTI1Ni45IDMwNi4yIDEyNjMuNCAzMTMuOCAxMjY0LjMgMzI0LjhDMTI2NC43IDMzMC4xIDEyNjMgMzM2LjYgMTI2MC4yIDM0MUMxMjU4LjUgMzQzLjUgMTI1NC4zIDM0Ny43IDEyNTEuOCAzNDkuM0MxMjQzLjIgMzU1IDEyMzIuMSAzNTcuNSAxMjE5LjcgMzU2LjNaTTg4MS40IDM1NS4yQzg3MC41IDM1My4yIDg2My42IDM0Ni44IDg2MS42IDMzNi43TDg2MSAzMzQuMUw4NjEgMzAxLjdMODYxIDI2OS40TDg1My42IDI2OS40TDg0Ni4xIDI2OS40TDg0Ni4xIDI2Mi41TDg0Ni4xIDI1NS41TDg1My42IDI1NS41TDg2MSAyNTUuNUw4NjEgMjQzLjhMODYxIDIzMi4yTDg2OSAyMzIuMkw4NzYuOSAyMzIuMkw4NzYuOSAyNDMuOEw4NzYuOSAyNTUuNUw4ODcuMSAyNTUuNUw4OTcuMiAyNTUuNUw4OTcuMSAyNjIuNEw4OTcuMSAyNjkuMkw4ODcgMjY5LjNMODc2LjkgMjY5LjRMODc3IDMwMS42TDg3Ny4xIDMzMy45TDg3Ny43IDMzNS40Qzg3OC42IDMzNy43IDg4MC4zIDMzOS42IDg4Mi40IDM0MC41Qzg4NC44IDM0MS41IDg4OS41IDM0MS43IDg5My41IDM0MUM4OTUuMSAzNDAuNyA4OTYuNSAzNDAuNiA4OTYuNiAzNDAuN0M4OTYuNyAzNDAuOSA4OTcuNCAzNDMuNyA4OTguMiAzNDcuMUM4OTkgMzUwLjQgODk5LjggMzUzLjMgODk5LjggMzUzLjZDOTAwIDM1NC4xIDg5Ny4zIDM1NC45IDg5My43IDM1NS4zQzg5MC4yIDM1NS44IDg4NC40IDM1NS43IDg4MS40IDM1NS4yWk05NDUuMyAzNTUuNUM5MzUuNCAzNTQgOTI4LjkgMzUwLjYgOTI0LjEgMzQ0LjNDOTIwLjcgMzM5LjkgOTE4LjcgMzM1LjEgOTE3LjMgMzI4LjNMOTE2LjcgMzI1LjRMOTE2LjYgMjkwLjVMOTE2LjUgMjU1LjVMOTI0LjQgMjU1LjVMOTMyLjQgMjU1LjVMOTMyLjUgMjg4LjlMOTMyLjYgMzIyLjRMOTMzLjQgMzI1LjFDOTM1LjggMzM0IDk0MS43IDMzOS41IDk1MC40IDM0MUM5NTkuNSAzNDIuNiA5NjguNiAzMzkuNCA5NzQgMzMyLjhDOTc1LjggMzMwLjcgOTc3LjkgMzI2LjUgOTc4LjkgMzIzTDk3OS42IDMyMC4zTDk3OS43IDI4Ny45TDk3OS44IDI1NS41TDk4Ny44IDI1NS41TDk5NS43IDI1NS41TDk5NS43IDMwNC45TDk5NS43IDM1NC4zTDk4OC4xIDM1NC4zTDk4MC41IDM1NC4zTDk4MC40IDM0NS4zTDk4MC4zIDMzNi4yTDk3OS4yIDMzOC40Qzk3Ny4yIDM0Mi4xIDk3NS43IDM0NC4yIDk3Mi45IDM0Ny4xQzk2OC42IDM1MS4zIDk2My4yIDM1NCA5NTYuMyAzNTUuMkM5NTMuNiAzNTUuNiA5NDcuNSAzNTUuOCA5NDUuMyAzNTUuNVpNNTcxLjQgMzUzLjVDNTcxLjIgMzUzIDU2MC40IDMyMy42IDU0Ny4zIDI4OC4xQzUzNC4yIDI1Mi42IDUyMy41IDIyMy40IDUyMy40IDIyMy4xQzUyMy4zIDIyMi44IDUyNSAyMjIuNyA1MzIuMSAyMjIuOEw1NDEgMjIyLjlMNTU0LjEgMjU5LjhDNTcxLjEgMzA3LjQgNTc1LjUgMzIwLjQgNTgwLjMgMzM3LjJDNTgwLjkgMzM5IDU4MS40IDM0MC4zIDU4MS41IDM0MC4yQzU4MS42IDM0MC4xIDU4Mi42IDMzNyA1ODMuNyAzMzMuNEM1ODcuNSAzMjAuMyA1OTIuNiAzMDQuOCA2MDYuNyAyNjQuMkM2MTQuNiAyNDEuNSA2MjEuMSAyMjIuOSA2MjEuMiAyMjIuOEM2MjEuMyAyMjIuNyA2MjUuMyAyMjIuNyA2MzAuMSAyMjIuOEw2MzguOSAyMjIuOUw2MTUgMjg4LjZMNTkxLjIgMzU0LjNMNTgxLjQgMzU0LjNMNTcxLjcgMzU0LjNMNTcxLjQgMzUzLjVaTTc1Mi4xIDMwNC45TDc1Mi4xIDI1NS41TDc1OS44IDI1NS42TDc2Ny41IDI1NS43TDc2Ny41IDI2NC42TDc2Ny42IDI3My41TDc2OC45IDI3MS4yQzc3My4xIDI2My4yIDc3OS41IDI1OCA3ODguMSAyNTUuNkw3OTEuNSAyNTQuN0w3OTcuOSAyNTQuN0w4MDQuMyAyNTQuN0w4MDcuMyAyNTUuNEM4MTAuNiAyNTYuMyA4MTUuMSAyNTguMiA4MTcuNiAyNjBDODI0LjIgMjY0LjUgODI4LjUgMjcxLjcgODMwLjQgMjgxLjZMODMxIDI4NC41TDgzMS4xIDMxOS40TDgzMS4zIDM1NC4zTDgyMy4zIDM1NC4zTDgxNS4zIDM1NC4zTDgxNS4zIDMyMi41QzgxNS4zIDMwMS42IDgxNS4yIDI4OS45IDgxNSAyODguMUM4MTQuMiAyODIuMyA4MTEuNSAyNzYuOCA4MDggMjczLjhDODAzLjkgMjcwLjMgNzk4IDI2OC41IDc5MS42IDI2OC44Qzc4Ny4yIDI2OS4xIDc4NC45IDI2OS43IDc4MC45IDI3MS42Qzc3NC44IDI3NC42IDc3MC42IDI4MC4yIDc2OC43IDI4Ny45TDc2OC4yIDI5MC4yTDc2OCAzMjIuM0w3NjcuOSAzNTQuM0w3NjAgMzU0LjNMNzUyLjEgMzU0LjNMNzUyLjEgMzA0LjlaTTEwMjIuOCAzMDQuOUwxMDIyLjggMjU1LjVMMTAzMC41IDI1NS42TDEwMzguMiAyNTUuN0wxMDM4LjMgMjYzLjJDMTAzOC4zIDI2OSAxMDM4LjQgMjcwLjcgMTAzOC44IDI3MC43QzEwMzkgMjcwLjcgMTAzOS44IDI2OS42IDEwNDAuNCAyNjguM0MxMDQyLjggMjYzLjYgMTA0Ni42IDI1OS45IDEwNTEuOSAyNTcuMkMxMDU2LjcgMjU0LjggMTA2My4xIDI1My44IDEwNjkuOSAyNTQuM0wxMDcyLjkgMjU0LjZMMTA3Mi45IDI2Mi41TDEwNzIuOSAyNzAuNEwxMDcwLjkgMjcwLjJDMTA2OS44IDI3MCAxMDY2LjQgMjY5LjkgMTA2My4yIDI2OS45TDEwNTcuNSAyNjkuOUwxMDU0LjUgMjcxQzEwNTAuNCAyNzIuNCAxMDQ4LjEgMjczLjkgMTA0NS4xIDI3Ni45QzEwNDIuNCAyNzkuNiAxMDQwLjYgMjgyLjUgMTAzOS40IDI4Ni4zTDEwMzguOSAyODguMkwxMDM4LjggMzIxLjNMMTAzOC43IDM1NC4zTDEwMzAuNyAzNTQuM0wxMDIyLjggMzU0LjNMMTAyMi44IDMwNC45Wk03MTMuNyAyOTQuOUM3MTMuMyAyOTAuMyA3MTEuMyAyODQuMiA3MDkgMjgwLjNDNzA3LjQgMjc3LjUgNzAyLjkgMjczLjEgNzAwLjMgMjcxLjdDNjk0LjYgMjY4LjYgNjg2LjIgMjY3LjcgNjc5LjEgMjY5LjZDNjczLjQgMjcxLjEgNjY3LjEgMjc1LjkgNjYzLjggMjgxLjRDNjYxLjMgMjg1LjYgNjU5IDI5Mi4zIDY1OSAyOTUuOUw2NTkgMjk3LjFMNjg2LjUgMjk3LjFMNzEzLjkgMjk3LjFMNzEzLjcgMjk0LjlaTTExNTMuMyAyOTQuOUMxMTUyLjkgMjkwLjMgMTE1MC45IDI4NC4yIDExNDguNiAyODAuM0MxMTQ3IDI3Ny41IDExNDIuNSAyNzMuMSAxMTM5LjkgMjcxLjdDMTEzNC4yIDI2OC42IDExMjUuNyAyNjcuNyAxMTE4LjcgMjY5LjZDMTExMyAyNzEuMSAxMTA2LjYgMjc1LjkgMTEwMy40IDI4MS40QzExMDAuOCAyODUuNiAxMDk4LjYgMjkyLjMgMTA5OC42IDI5NS45TDEwOTguNiAyOTcuMUwxMTI2IDI5Ny4xTDExNTMuNSAyOTcuMUwxMTUzLjMgMjk0LjlaIi8+PC9zdmc+Cg==", mark: "data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNDMzIiBoZWlnaHQ9IjM2NyIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIiB2aWV3Qm94PSIwIDAgNDMzIDM2NyI+PHBvbHlnb24gZmlsbD0iIzhFRERCNCIgcG9pbnRzPSIyNDUuNiw5LjUgMjc5LjMsMjQ4LjggNTQuNSwzMzUuNCIvPjxwb2x5Z29uIGZpbGw9IiMyRThCNUUiIHBvaW50cz0iMjQ1LjYsOS41IDQzMS43LDMzNS4zIDI3OS4zLDI0OC44Ii8+PHBvbHlnb24gZmlsbD0iIzUyQUY4MCIgcG9pbnRzPSI1NC41LDMzNS40IDI3OS4zLDI0OC44IDQzMS43LDMzNS4zIi8+PHBhdGggZmlsbD0iI0M5QTI0RSIgZD0iTTEyMS44IDM1Ny43QzEwNS4xIDM1NyA4Ny44IDM1NC40IDcyLjggMzUwLjFDNjIuNSAzNDcuMiA1My42IDM0My44IDQ0IDMzOS4xQzI5LjggMzMyLjIgMTguNiAzMjQuMyA4LjYgMzE0LjRDNC4xIDMxMCAwLjUgMzA1LjkgMC41IDMwNS4zQzAuNSAzMDUuMSAxLjMgMzA0LjQgMi4zIDMwMy42TDQuMiAzMDIuMkw3LjggMzA1LjVDNDQuNCAzMzguMyAxMDQuNCAzNTEuNCAxNjUuMyAzMzkuOUMxOTIuMyAzMzQuOCAyMjAuOSAzMjQuMiAyNDIuNSAzMTEuM0MyOTIuNCAyODEuNSAzMzUuOCAyMzEgMzYyLjcgMTcxLjRDMzY3LjkgMTYwLjEgMzcyLjkgMTQ3LjMgMzcyLjMgMTQ3LjFDMzcyLjEgMTQ3IDM2Ny4yIDE0NS41IDM2MS42IDE0My43QzM1NS45IDE0MiAzNTEuMiAxNDAuMyAzNTEgMTQwLjFDMzUwLjkgMTM5LjggMzUwLjcgMTM5LjQgMzUwLjcgMTM5LjFDMzUwLjcgMTM4LjUgNDA2LjkgODIuMyA0MDcuNCA4Mi4zQzQwNy42IDgyLjMgNDA4IDgyLjUgNDA4LjQgODIuN0w0MDkgODMuMUw0MTMuNiAxMjEuM0M0MTYuNyAxNDcuNSA0MTggMTU5LjcgNDE3LjggMTYwLjFDNDE3LjYgMTYwLjQgNDE3LjIgMTYwLjYgNDE2LjggMTYwLjdDNDE2LjUgMTYwLjggNDExLjEgMTU5LjIgNDA0LjkgMTU3LjNDMzk4LjYgMTU1LjMgMzkzLjQgMTUzLjggMzkzLjMgMTUzLjlDMzkzLjIgMTU0LjEgMzkyLjMgMTU2LjIgMzkxLjMgMTU4LjdDMzcxLjUgMjA5LjQgMzQzLjggMjUzLjEgMzEwLjkgMjg1LjNDMjg4IDMwNy44IDI2NC4yIDMyNCAyMzcgMzM1LjZDMjA1LjcgMzQ5LjEgMTczLjggMzU2LjQgMTQwLjQgMzU3LjdDMTMxLjYgMzU4LjEgMTMxLjIgMzU4LjEgMTIxLjggMzU3LjdaIi8+PC9zdmc+Cg==" };
  const RATIO = { lockup: 3.4086, mark: 1.1798 };
  // LOGO-DATA:END
  const SITE_DEFAULT = "https://finlitventures.com";
  let prefs = { enabled: true, disabledHosts: [] };
  let host = null, root = null, bubble = null, panel = null, panelState = null, pinned = false, timer = 0;

  const allowed = () => prefs.enabled !== false && !(prefs.disabledHosts || []).includes(location.hostname);
  try {
    chrome.storage.local.get({ enabled: true, disabledHosts: [] }).then((p) => { prefs = p; }).catch(() => {});
    chrome.storage.onChanged.addListener((c, area) => {
      if (area !== "local") return;
      if (c.enabled) prefs.enabled = c.enabled.newValue !== false;
      if (c.disabledHosts) prefs.disabledHosts = c.disabledHosts.newValue || [];
      if (!allowed()) { hideBubble(); closePanel(); }
    });
  } catch { /* extension reloaded: this page script is stale and does nothing */ }

  /** Same rule as lib/text.js cleanSelection (the background worker applies it again). */
  function clean(raw) {
    let t = String(raw || "").replace(/[​-‍﻿]/g, "").replace(/\s+/g, " ").trim();
    t = t.replace(/^[\s"'“”‘’(\[{<]+|[\s"'“”‘’)\]}>.,;:!?]+$/g, "");
    if (t.length < 2 || t.length > MAX || t.split(" ").length > WORDS) return null;
    if (!/[A-Za-z]{2}/.test(t) || /@|:\/\/|^www\./i.test(t)) return null;
    return t;
  }

  const inBox = (n) => !!(n && n.closest && n.closest('input,textarea,select,[contenteditable=""],[contenteditable="true"],[role="textbox"]'));
  function selection() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return null;
    const a = document.activeElement;
    if (a && (/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) || a.isContentEditable)) return null;
    const n = sel.anchorNode && (sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement);
    if (inBox(n) || (host && (n === host || host.contains(n)))) return null;
    const text = clean(sel.toString());
    const r = text && sel.getRangeAt(0).getBoundingClientRect();
    return text && r && (r.width || r.height) ? { text, rect: r } : null;
  }

  // ---- the one element this script adds, with everything inside a closed shadow root
  const CSS = `
:host{all:initial}
*{box-sizing:border-box;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{position:fixed;inset:0;pointer-events:none;z-index:2147483647;color:var(--ink);--bg:#fff;--ink:#10231a;--mut:#56685e;--line:#dce8e0;--g:#0f6b45;--gd:#0b4d33;--tint:#eaf5ee;--tint2:#f4f9f6;--bar:#dbe8e0;--warn:#8a5a00;--warnbg:#fff4dc}
@media (prefers-color-scheme:dark){.wrap{--bg:#10201a;--ink:#e8f3ec;--mut:#9db3a7;--line:#25382f;--g:#3fbf85;--gd:#1d7a52;--tint:#173125;--tint2:#13271e;--bar:#27402f;--warn:#f0c36a;--warnbg:#3a2f12}}
.bubble{position:fixed;pointer-events:auto;height:30px;padding:0 6px;border-radius:9px;border:1px solid #d9e2dc;background:#fff;box-shadow:0 4px 14px rgba(0,0,0,.22);cursor:pointer;display:none;align-items:center;justify-content:center;animation:pop .14s ease-out}
.bubble.on{display:flex}.bubble:hover{border-color:var(--g);box-shadow:0 5px 16px rgba(0,0,0,.28)}
.vh{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}.hd .hl{flex:1;display:flex;align-items:center}
.lg{display:inline-flex;align-items:center;line-height:0}.lg-txt{line-height:1.1;font:700 13px Georgia,"Times New Roman",serif;color:var(--ink)}.lg .lg-light{display:block}.lg .lg-dark{display:none}
@media (prefers-color-scheme:dark){.panel .lg .lg-light{display:none}.panel .lg .lg-dark{display:block}}.bubble:focus-visible,button:focus-visible,a:focus-visible{outline:2px solid var(--g);outline-offset:2px}
.panel{position:fixed;pointer-events:auto;width:380px;max-width:calc(100vw - 24px);max-height:min(88vh,660px);overflow:auto;background:var(--bg);border:1px solid var(--line);border-radius:16px;box-shadow:0 18px 50px rgba(0,0,0,.28);display:none;animation:pop .16s ease-out;font-size:14px;line-height:1.45}
.panel.on{display:block}
@keyframes pop{from{opacity:0;transform:translateY(4px) scale(.98)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.bubble,.panel{animation:none}}
.hd{display:flex;align-items:center;gap:8px;padding:12px 14px 10px}
.hd .t{flex:1;font:700 16px/1.2 Georgia,"Times New Roman",serif}
.ib{width:28px;height:28px;border:0;border-radius:8px;background:none;color:var(--mut);cursor:pointer;display:grid;place-items:center;padding:0;font-size:16px}
.ib:hover{background:var(--tint)}.ib[aria-pressed=true]{color:var(--g);background:var(--tint)}
.tabs{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:0 14px 10px}
.tab{border:1px solid var(--line);background:var(--tint2);color:var(--mut);border-radius:10px;padding:8px;font-weight:600;font-size:13px;cursor:pointer}
.tab[aria-selected=true]{background:var(--tint);color:var(--g);border-color:var(--g)}
.body{padding:0 14px 12px}
.co{display:flex;gap:10px;align-items:flex-start;margin-bottom:10px}
.co h2{margin:0;font:700 17px/1.25 Georgia,"Times New Roman",serif}.co small{display:block;color:var(--mut);font-size:12px;margin-top:2px}
.co a{margin-left:auto;color:var(--mut);display:grid;place-items:center;width:28px;height:28px;border-radius:8px}.co a:hover{background:var(--tint);color:var(--g)}
.sc{display:grid;grid-template-columns:150px 1fr;gap:10px;margin-bottom:10px}
@media (max-width:420px){.sc{grid-template-columns:1fr}}
.big{background:var(--tint);border-radius:12px;padding:10px 12px}
.big .l{font-size:12px;font-weight:600;color:var(--mut);display:flex;align-items:center;gap:6px}
.big .n{font:700 34px/1.1 Georgia,"Times New Roman",serif}.big .n span{font:500 14px system-ui;color:var(--mut)}
.chip{display:inline-block;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700;background:var(--g);color:#fff}
.chip.mid{background:#b9770e}.chip.low{background:#b5413b}.chip.soft{background:var(--tint);color:var(--g);border:1px solid var(--line)}
.bars{display:grid;gap:10px;align-content:center}.bar .r{display:flex;justify-content:space-between;font-size:12px;font-weight:600}.bar i{display:block;height:6px;border-radius:3px;background:var(--bar);margin-top:4px;overflow:hidden}.bar u{display:block;height:100%;background:var(--g);border-radius:3px}
.fig{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--line);border-bottom:1px solid var(--line);margin:0 0 10px}
.fig div{padding:8px 4px;text-align:center;border-left:1px solid var(--line)}.fig div:first-child{border-left:0}.fig small{display:block;font-size:11px;color:var(--mut);font-weight:600}.fig b{font-size:13px}

.what{font-size:12px;color:var(--mut);margin:0 0 10px}
.btn{display:flex;gap:8px;align-items:center;justify-content:center;width:100%;border:0;border-radius:12px;background:var(--gd);color:#fff;font-weight:700;font-size:14px;padding:11px;text-decoration:none;cursor:pointer}.btn:hover{background:var(--g)}
.btn.ghost{background:var(--tint);color:var(--g);border:1px solid var(--line);margin-bottom:8px}
.term h2{margin:0;font:700 22px/1.2 Georgia,"Times New Roman",serif}.term .row{display:flex;gap:8px;align-items:center;margin-bottom:8px}.term .row .chip{margin-left:auto}
.term p{margin:0 0 10px}.fx{display:flex;gap:8px;background:var(--tint2);border:1px solid var(--line);border-radius:10px;padding:9px 11px;margin-bottom:10px;font-size:13px}
.hint{color:var(--mut);margin:0 0 10px}.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}.chips button{border:1px solid var(--line);background:var(--tint2);color:var(--ink);border-radius:999px;padding:5px 10px;font-size:12px;font-weight:600;cursor:pointer}.chips button:hover{border-color:var(--g)}
.pz{border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:10px}
.pz .h{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}.pz .h b{font-size:13px;display:flex;align-items:center;gap:6px}
.pz .v{font:700 20px/1 Georgia,"Times New Roman",serif}.pz .v span{font:500 12px system-ui;color:var(--mut)}
.pz .bars{gap:8px}.pz .pv{display:flex;align-items:center;gap:8px}
.pz.off{background:var(--tint2);color:var(--mut);font-size:12px;display:flex;gap:8px;align-items:center}.pz.off a{color:var(--g);font-weight:700;margin-left:auto;white-space:nowrap}
.lock{display:flex;gap:8px;align-items:flex-start;background:var(--warnbg);color:var(--warn);border-radius:12px;padding:10px 12px;margin-bottom:10px;font-size:13px}
.sk{height:14px;border-radius:7px;background:var(--bar);margin:10px 0;animation:sk 1.1s ease-in-out infinite alternate}@keyframes sk{from{opacity:.5}to{opacity:1}}
.ft{border-top:1px solid var(--line);padding:8px 14px 10px;font-size:11px;color:var(--mut)}
.err{background:var(--warnbg);color:var(--warn);border-radius:12px;padding:10px 12px;margin-bottom:10px}
`;

  const NS = "http://www.w3.org/2000/svg";
  function icon(kind, size = 16) {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", size); s.setAttribute("height", size); s.setAttribute("aria-hidden", "true");
    s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "2"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
    const p = (d) => { const e = document.createElementNS(NS, "path"); e.setAttribute("d", d); s.appendChild(e); };
    if (kind === "open") { p("M14 4h6v6"); p("M20 4l-9 9"); p("M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"); }
    else if (kind === "close") { p("M6 6l12 12"); p("M18 6L6 18"); }
    else if (kind === "pin") { p("M12 17v5"); p("M9 3h6l-1 6 3 3v2H7v-2l3-3z"); }
    else if (kind === "sound") { p("M4 9v6h4l5 4V5L8 9z"); p("M16.5 8.5a5 5 0 0 1 0 7"); }
    else if (kind === "info") { p("M12 8h.01"); p("M11 12h1v5h1"); const c = document.createElementNS(NS, "circle"); c.setAttribute("cx", 12); c.setAttribute("cy", 12); c.setAttribute("r", 9); s.appendChild(c); }
    else if (kind === "lock") { p("M7 11V8a5 5 0 0 1 10 0v3"); p("M5 11h14v9H5z"); }
    return s;
  }
  /** The FinLit logo of the 6 Dec 2026 pack (task #677; never stretched, recoloured or put on a box). The card shows the lockup (the mark with "FinLit" over
   *  "Ventures"): the light lockup on light, the dark one in dark mode. The small button by a selection is always white, so it shows the mark alone in its light
   *  colours. The pictures travel inside this script (LOGO and RATIO, written by extension/make-icons.py from the pack's SVGs), so no extension file is opened
   *  to pages; each is drawn at its own width-to-height ratio. A page whose rules refuse such pictures gets the name in words instead, never an empty button. */
  function logo(height, kind = "lockup") {
    const s = document.createElement("span"); s.className = "lg";
    const pics = kind === "mark" ? [["light", LOGO.mark]] : [["light", LOGO.light], ["dark", LOGO.dark]];
    let left = pics.length;
    const words = () => { if (--left === 0) { s.className = "lg lg-txt"; s.textContent = "FinLit Ventures"; } };
    for (const [v, src] of pics) {
      const i = document.createElement("img");
      i.className = "lg-" + v; i.alt = ""; i.height = height; i.setAttribute("aria-hidden", "true");
      i.style.width = `${(height * RATIO[kind]).toFixed(2)}px`; i.style.height = `${height}px`;
      i.addEventListener("error", () => { i.remove(); words(); }, { once: true });
      i.src = src;
      s.appendChild(i);
    }
    return s;
  }
  function el(tag, cls, text, attrs) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    return e;
  }

  function ensureHost() {
    if (host) return;
    host = document.createElement("finlit-extension");
    host.setAttribute("style", "all:initial");
    root = host.attachShadow({ mode: "closed" });
    try { const sheet = new CSSStyleSheet(); sheet.replaceSync(CSS); root.adoptedStyleSheets = [sheet]; }
    catch { const st = document.createElement("style"); st.textContent = CSS; root.appendChild(st); }
    const wrap = el("div", "wrap");
    bubble = el("button", "bubble", null, { type: "button", "aria-label": "Look up on FinLit", title: "Look up on FinLit" });
    bubble.appendChild(logo(20, "mark"));
    bubble.addEventListener("mousedown", (e) => e.preventDefault());       // keep the person's selection
    bubble.addEventListener("click", () => { if (bubble._sel) openPanel(bubble._sel.text, bubble._sel.rect); });
    panel = el("div", "panel", null, { role: "dialog", "aria-label": "FinLit Ventures" });
    wrap.append(bubble, panel);
    root.appendChild(wrap);
    document.documentElement.appendChild(host);
  }

  function hideBubble() { if (bubble) bubble.classList.remove("on"); }
  function showBubble(sel) {
    ensureHost();
    bubble._sel = sel;
    const r = sel.rect, vw = window.innerWidth, vh = window.innerHeight;
    bubble.style.left = `${Math.max(6, Math.min(r.right + 4, vw - 38))}px`;
    bubble.style.top = `${r.bottom + 36 > vh ? Math.max(6, r.top - 36) : r.bottom + 6}px`;
    bubble.classList.add("on");
  }
  function closePanel() { if (panel) panel.classList.remove("on"); panelState = null; pinned = false; }
  function place(rect) {
    const vw = window.innerWidth, vh = window.innerHeight, w = Math.min(380, vw - 24);
    const left = Math.max(12, Math.min(rect ? rect.left : vw - w - 12, vw - w - 12));
    const top = Math.max(12, Math.min(rect ? rect.bottom + 10 : 12, vh - 420));
    panel.style.left = `${left}px`; panel.style.top = `${top}px`;
  }

  const send = (m) => new Promise((resolve) => {
    try { chrome.runtime.sendMessage(m, (r) => resolve(chrome.runtime.lastError ? { ok: false, kind: "offline", message: "The FinLit extension was updated. Reload this page." } : r)); }
    catch { resolve({ ok: false, kind: "offline", message: "The FinLit extension was updated. Reload this page." }); }
  });
  const link = (site, path, cls, label) => { const a = el("a", cls, null, { href: site + path, target: "_blank", rel: "noopener noreferrer" }); if (label) { a.append(icon("open", 15), document.createTextNode(label)); } return a; };

  // ---- the panel
  function frame(title) {
    panel.replaceChildren();
    const hd = el("div", "hd");
    const lg = el("span", "hl", null); lg.appendChild(logo(28));
    const pin = el("button", "ib", null, { type: "button", "aria-label": "Keep this card open", "aria-pressed": String(pinned), title: "Keep open" });
    pin.appendChild(icon("pin", 16));
    pin.addEventListener("click", () => { pinned = !pinned; pin.setAttribute("aria-pressed", String(pinned)); });
    const x = el("button", "ib", null, { type: "button", "aria-label": "Close", title: "Close (Esc)" });
    x.appendChild(icon("close", 16));
    x.addEventListener("click", closePanel);
    hd.append(lg, el("span", "t vh", title || "FinLit Ventures"), pin, x);   // the logo shows the name; the words stay for screen readers
    const body = el("div", "body");
    const ft = el("div", "ft", "Describes; not a recommendation. Information only, not investment advice.");
    panel.append(hd, body, ft);
    return { hd, body };
  }

  function skeleton(body) { body.replaceChildren(el("div", "sk"), el("div", "sk"), el("div", "sk")); body.firstChild.style.width = "60%"; }

  function glossaryView(body, g, site) {
    const box = el("div", "term");
    const row = el("div", "row");
    row.appendChild(el("h2", null, g.term));
    if ("speechSynthesis" in window) {
      const sp = el("button", "ib", null, { type: "button", "aria-label": `Listen to “${g.term}”`, title: "Listen" });
      sp.appendChild(icon("sound", 16));
      sp.addEventListener("click", () => { try { window.speechSynthesis.cancel(); window.speechSynthesis.speak(new SpeechSynthesisUtterance(g.term)); } catch { /* no voice */ } });
      row.appendChild(sp);
    }
    row.appendChild(el("span", "chip soft", g.topic || "Financial term"));
    box.append(row, el("p", null, g.meaning));
    if (g.formula) { const f = el("div", "fx"); f.appendChild(icon("info", 16)); f.appendChild(el("span", null, `Formula: ${g.formula}`)); box.appendChild(f); }
    box.appendChild(link(site, `/glossary#${encodeURIComponent(g.id)}`, "btn ghost", "Read more in the FinLit glossary"));
    body.replaceChildren(box);
  }

  const bandClass = (w) => (w === "Strong" || w === "Healthy" ? "" : w === "Average" ? "mid" : "low");
  /** The card shows FinLit Prism, FinLit's only company score, on a plan that has it (task #283). */
  function bar(label, score) {
    const b = el("div", "bar"), r = el("div", "r"); r.append(el("span", null, label), el("span", null, score == null ? "–" : `${score}/100`));
    const i = el("i"); const u = el("u"); u.style.width = `${score == null ? 0 : Math.max(0, Math.min(100, score))}%`; i.appendChild(u); b.append(r, i); return b;
  }
  /** FinLit Prism (Gold): its score and label with the four parts, or the plain reason there is no rating. */
  function prismView(p) {
    if (!p) return null;
    const name = p.name || "FinLit Prism";
    const box = el("div", "pz"), h = el("div", "h"), t = el("b", null, name);
    h.appendChild(t);
    if (p.rated) {
      const v = el("div", "v", String(p.score)); v.appendChild(el("span", null, " /100"));
      const right = el("div", "pv"); right.append(v, el("span", "chip " + bandClass(p.label), (p.label || "") + (p.provisional ? " · provisional" : "")));
      h.appendChild(right); box.appendChild(h);
      const bars = el("div", "bars");
      for (const part of p.parts || []) bars.appendChild(bar(part.label, part.score));
      box.appendChild(bars);
    } else { box.append(h, el("p", "hint", p.why || `${name} has no rating for this company yet.`)); }
    return box;
  }
  function companyView(body, d, site, others, swap) {
    const frag = document.createDocumentFragment();
    const co = el("div", "co"), who = el("div");
    who.append(el("h2", null, d.name || d.symbol), el("small", null, [d.symbol, d.sector].filter(Boolean).join(" · ")));
    co.append(who, link(site, d.url || `/stocks/${d.symbol}`, "", null));
    co.lastChild.setAttribute("aria-label", "Open on FinLit"); co.lastChild.appendChild(icon("open", 16));
    frag.appendChild(co);
    // FinLit Prism only (task #283), on a plan that has it; any other plan: a locked note and the way to sign in or see plans.
    if (d.locked || d.model !== "prism") {
      const parts = [d.price != null ? `Price ₹${d.price.toLocaleString("en-IN")}` : null, d.marketCapCr ? `Market value ${fmtCr(d.marketCapCr)}` : null].filter(Boolean);
      if (parts.length) frag.appendChild(el("p", "hint", parts.join(" · ")));
      const o = el("div", "pz off"); o.append(icon("lock", 16), el("span", null, d.lockedWhy || "FinLit Prism, FinLit's only company score, comes with a plan that has it."));
      frag.appendChild(o);
      frag.appendChild(link(site, d.signedIn ? "/plans" : "/login", "btn ghost", d.signedIn ? "See plans" : "Sign in to FinLit"));
    } else {
      frag.appendChild(prismView(d.prism) || el("p", "hint", "FinLit Prism is not available for this company yet."));
      const f = d.figures;
      if (f || d.marketCapCr) {
        const g = f || {}, fig = el("div", "fig");
        for (const [k, v] of [["MCap", d.marketCapCr ? fmtCr(d.marketCapCr) : "–"], ["PE", g.pe == null ? "–" : g.pe.toFixed(1)], ["ROE", g.roe == null ? "–" : `${g.roe.toFixed(1)}%`], ["Debt/Equity", g.debtToEquity == null ? "–" : g.debtToEquity.toFixed(2)]]) {
          const c = el("div"); c.append(el("small", null, k), el("b", null, v)); fig.appendChild(c);
        }
        frag.appendChild(fig);
      }
    }
    if (others && others.length) {
      frag.appendChild(el("p", "hint", "Not this one?"));
      const chips = el("div", "chips");
      for (const o of others) { const b = el("button", null, o.name, { type: "button" }); b.addEventListener("click", () => swap(o.symbol, o.name)); chips.appendChild(b); }
      frag.appendChild(chips);
    }
    frag.appendChild(link(site, d.url || `/stocks/${d.symbol}`, "btn", "Open full analysis on FinLit"));
    body.replaceChildren(frag);
  }
  const fmtCr = (v) => (v >= 100000 ? `₹${(v / 100000).toFixed(1)} L Cr` : `₹${Math.round(v).toLocaleString("en-IN")} Cr`);

  /** The card could not be loaded: the company is still named, with a note and the button that opens it on FinLit, so a lookup never ends in a dead end. */
  function companyFallback(body, symbol, name, r, site) {
    const frag = document.createDocumentFragment();
    const co = el("div", "co"), who = el("div");
    who.append(el("h2", null, name || symbol), el("small", null, symbol));
    co.appendChild(who);
    frag.append(co, el("p", "hint", r.message || "The card could not be loaded."), link(site, `/stocks/${encodeURIComponent(symbol)}`, "btn", "Open on FinLit"));
    body.replaceChildren(frag);
  }

  function errView(body, r, site) {
    const e = el("div", "err", r.message || "Something went wrong.");
    body.replaceChildren(e);
    if (r.kind === "text" || r.kind === "notfound") body.appendChild(link(site, "/glossary", "btn ghost", "Open the FinLit glossary"));
  }

  async function openPanel(text, rect) {
    ensureHost(); hideBubble();
    const mine = (panelState = { text });
    const { body } = frame("FinLit Ventures");
    skeleton(body);
    place(rect); panel.classList.add("on");
    const r = await send({ type: "lookup", text });
    if (panelState !== mine) return;                                        // closed, or another lookup was opened meanwhile
    const site = (r && r.site) || SITE_DEFAULT;
    if (!r || !r.ok) { errView(body, r || { message: "Something went wrong." }, site); return; }
    const hasG = !!r.glossary, hasC = !!r.company;
    if (!hasG && !hasC) {
      const nf = el("div", "term");
      nf.append(el("h2", null, r.text), el("p", "hint", r.companyListMissing ? "FinLit has no glossary term for this, and the company list could not be loaded. Check your connection and try again." : "FinLit has no glossary term or listed company with this name yet."));
      if (r.related && r.related.length) {
        nf.appendChild(el("p", "hint", "Did you mean"));
        const chips = el("div", "chips");
        for (const t of r.related) { const b = el("button", null, t.term, { type: "button" }); b.addEventListener("click", () => glossaryView(body, t, site)); chips.appendChild(b); }
        nf.appendChild(chips);
      }
      nf.appendChild(link(site, "/glossary", "btn ghost", "Open the FinLit glossary"));
      body.replaceChildren(nf);
      return;
    }
    const gBody = el("div"), cBody = el("div");
    let loadedC = false;
    const show = async (which) => {
      body.replaceChildren(which === "g" ? gBody : cBody);
      if (which === "c" && !loadedC) { loadedC = true; await loadCompany(r.company.symbol); }
    };
    const loadCompany = async (symbol, name) => {
      skeleton(cBody);
      const c = await send({ type: "company", symbol });
      if (panelState !== mine) return;
      if (!c || !c.ok) { companyFallback(cBody, symbol, name || (symbol === r.company.symbol ? r.company.name : symbol), c || { message: "Something went wrong." }, site); return; }
      companyView(cBody, c.data, site, symbol === r.company.symbol ? r.company.others : [], (s, n) => loadCompany(s, n));
    };
    if (hasG) glossaryView(gBody, r.glossary, site);
    if (hasG && hasC) {
      const tabs = el("div", "tabs", null, { role: "tablist" });
      const tc = el("button", "tab", "Company", { type: "button", role: "tab" }), tg = el("button", "tab", "Glossary", { type: "button", role: "tab" });
      const pick = (w) => { tc.setAttribute("aria-selected", String(w === "c")); tg.setAttribute("aria-selected", String(w === "g")); show(w); };
      tc.addEventListener("click", () => pick("c")); tg.addEventListener("click", () => pick("g"));
      tabs.append(tc, tg);
      panel.insertBefore(tabs, panel.querySelector(".body"));
      pick("g");                                                          // an exact glossary term wins; the company is one tap away
    } else show(hasG ? "g" : "c");
  }

  // ---- when to offer the button: only after a person has finished selecting
  function onSelect(e) {
    if (!allowed()) return;
    if (e && e.composedPath && host && e.composedPath().includes(host)) return;
    clearTimeout(timer);
    timer = setTimeout(() => { const s = selection(); if (s) showBubble(s); else hideBubble(); }, 140);
  }
  document.addEventListener("mouseup", onSelect, true);
  document.addEventListener("keyup", (e) => { if (e.key === "Shift" || e.key.startsWith("Arrow")) onSelect(e); }, true);
  document.addEventListener("mousedown", (e) => {
    if (host && e.composedPath().includes(host)) return;
    hideBubble();
    if (panel && panel.classList.contains("on") && !pinned) closePanel();
  }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && panel && panel.classList.contains("on")) closePanel(); }, true);

  // the right-click menu and the keyboard shortcut ask for the person's current selection (or the menu's text)
  try {
    chrome.runtime.onMessage.addListener((m) => {
      if (!m || m.type !== "show" || !allowed()) return;
      const s = selection();
      const text = clean(m.text) || (s && s.text);
      if (text) openPanel(text, s ? s.rect : null);
    });
  } catch { /* stale script */ }
})();
