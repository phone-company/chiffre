// Schreiben als Vollseite; "chiffre.classicWrite" = 1 bringt die alte Seite zurück (nur für Prüfungen)
try { if (localStorage.getItem("chiffre.classicWrite") !== "1") document.body.classList.add("tidy"); } catch (e) { document.body.classList.add("tidy"); }
// <crypto>
const enc = new TextEncoder(), dec = new TextDecoder();
function b64(u8) { let s = ""; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); }
function ub64(s) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
const ITER = 600000;
async function deriveKey(pw, salt, iter) {
  const pb = enc.encode(pw);   // nur alte Tresore (v1); die Bytes werden nach dem Import überschrieben, die Ableitung bleibt gleich
  let base; try { base = await crypto.subtle.importKey("raw", pb, "PBKDF2", false, ["deriveKey"]); } finally { pb.fill(0); }
  return crypto.subtle.deriveKey({ name: "PBKDF2", salt, iterations: iter, hash: "SHA-256" }, base, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
}
/* Argon2id: Neue Tresore (Format v2) leiten den Schlüssel mit Argon2id ab, ältere (v1) mit PBKDF2, bis sie beim Entsperren automatisch umgestellt werden.
   Das WebAssembly-Modul ist die offizielle Argon2-Referenzimplementierung (P-H-C/phc-winner-argon2, unverändert) mit einer dünnen Hülle ohne Krypto-Code.
   Quelltext, Build und Prüfung gegen zwei unabhängige Umsetzungen liegen in tools/argon2/. */
const A2 = { m: 65536, t: 6, p: 1 };   // 64 MiB, 6 Durchläufe, 1 Thread (Version 1.45.37 nutzte 3: solche Tresore werden beim Entsperren angehoben)
const ARGON_KAT = "f137f8e186a403a679ccd0606e5ab5dcdafe43c1640855ac8c6e33e9bd63eeb3";   // Argon2id("password", "somesalt", t=1, m=8 KiB, p=1)
const ARGON_B64 = "AGFzbQEAAAABPwpgA39/fwF/YAJ/fwBgAn9/AX9gAAF/YAZ/f39/f38Bf2ABfwF/YAF/AGAEf39/fwF/YAN/f38AYAR/f39/AAMfHgMDBAECAAAFBgIBAQEBAQEHBQUBCAIBCQICAAEABwQFAXABBAQFAwEABAYPAn8BQfCwBAt/AEHwsAQLBzcFBm1lbW9yeQIABmlvX3B0cgAACG1lbV9iYXNlAAELX19oZWFwX2Jhc2UDAQhhcmdvbjJpZAACCQkBAEEBCwMDBAYKk18eCABB4I6AgAALDgBB8LCEgABBD2pBcHELiQIBAn8jgICAgABB0ABrIgYkgICAgABBASEHAkAgAkUNACAAQYAgSw0AIAFBv39qQUdJDQAgBEG/f2pBQEkNACAEQQN0IANLDQAgBUG/f2pBQ0kNACAGQQA2AkwgBkGBgICAADYCSCAGQYKAgIAANgJEIAZCgYCAgLACNwI8IAYgBDYCOCAGIAM2AjQgBiACNgIwIAZCADcCKCAGQgA3AiAgBiABNgIcIAZB4K6AgAA2AhggBiAANgIUIAZB4I6AgAA2AhAgBiAFNgIMIAZBoK+AgAA2AgggBkEIakECEImAgIAAIQRBAEEAOgDgsICAACAEQQBHQQF0IQcLIAZB0ABqJICAgIAAIAcLDQBBAEEAOgDgsICAAAs4AQF/QWohAgJAQQAtAOCwgIAADQBBAEEBOgDgsICAACAAQfCwhIAAQQ9qQXBxNgIAQQAhAgsgAguuAwEDfwJAAkAgAkEITw0AIAAhAwwBCwJAIAEgAHJBB3FFDQAgACEDDAELAkACQCACQXhqIgRBA3ZBAWpBB3EiBQ0AIAAhAwwBCyACIAVBA3RrIQIgACEDA0AgAyABKQMANwMAIAFBCGohASADQQhqIQMgBUF/aiIFDQALCyAEQThJDQADQCADIAEpAwA3AwAgAyABKQMINwMIIAMgASkDEDcDECADIAEpAxg3AxggAyABKQMgNwMgIAMgASkDKDcDKCADIAEpAzA3AzAgAyABKQM4NwM4IAFBwABqIQEgA0HAAGohAyACQUBqIgJBB0sNAAsLAkAgAkUNAAJAAkAgAkEHcSIFDQAgAiEEDAELIAJBeHEhBANAIAMgAS0AADoAACADQQFqIQMgAUEBaiEBIAVBf2oiBQ0ACwsgAkEISQ0AA0AgAyABLQAAOgAAIAMgAS0AAToAASADIAEtAAI6AAIgAyABLQADOgADIAMgAS0ABDoABCADIAEtAAU6AAUgAyABLQAGOgAGIAMgAS0ABzoAByADQQhqIQMgAUEIaiEBIARBeGoiBA0ACwsgAAvgBAMCfwF+AX8CQAJAAkAgAkUNACAAQQdxDQELIAIhAyAAIQQMAQsgACABOgAAIABBAWohBCACQX9qIgNFDQAgBEEHcUUNACAAIAE6AAEgAEECaiEEIAJBfmoiA0UNACAEQQdxRQ0AIAAgAToAAiAAQQNqIQQgAkF9aiIDRQ0AIARBB3FFDQAgACABOgADIABBBGohBCACQXxqIgNFDQAgBEEHcUUNACAAIAE6AAQgAEEFaiEEIAJBe2oiA0UNACAEQQdxRQ0AIAAgAToABSAAQQZqIQQgAkF6aiIDRQ0AIARBB3FFDQAgACABOgAGIABBB2ohBCACQXlqIgNFDQAgBEEHcUUNACAAIAE6AAcgAkF4aiEDIABBCGohBAsCQCADQQhJDQAgAUH/AXFBgYKECGytQoGAgIAQfiEFAkAgA0F4aiIGQQN2QQFqQQdxIgJFDQAgAyACQQN0ayEDA0AgBCAFNwMAIARBCGohBCACQX9qIgINAAsLIAZBOEkNAANAIAQgBTcDOCAEIAU3AzAgBCAFNwMoIAQgBTcDICAEIAU3AxggBCAFNwMQIAQgBTcDCCAEIAU3AwAgBEHAAGohBCADQUBqIgNBB0sNAAsLAkAgA0UNAAJAAkAgA0EHcSICDQAgAyEGDAELIANBeHEhBgNAIAQgAToAACAEQQFqIQQgAkF/aiICDQALCyADQQhJDQADQCAEIAE6AAcgBCABOgAGIAQgAToABSAEIAE6AAQgBCABOgADIAQgAToAAiAEIAE6AAEgBCABOgAAIARBCGohBCAGQXhqIgYNAAsLIAALBABBAAsCAAvvAQEEfyOAgICAAEEwayICJICAgIAAAkAgABCSgICAACIDDQBBZiEDIAFBAksNACACQQA2AgQgAiABNgIkIAIgACgCODYCCCACIAAoAjAiAzYCHCACIAAoAig2AgwgAiAAKAI0IgQ2AiAgAiAAKAIsIgEgA0EDdCIFIAEgBUsbIANBAnQiBW4iATYCFCACIAFBAnQ2AhggAiABIAVsNgIQAkAgBCADTQ0AIAIgAzYCIAsgAkEEaiAAEJWAgIAAIgMNACACQQRqEJGAgIAAIgMNACAAIAJBBGoQj4CAgABBACEDCyACQTBqJICAgIAAIAMLEAAgACABQYAIEIaAgIAAGgsQACAAIAFBgAgQhYCAgAAaC4cBAQR/QYB4IQIDQCAAIAJqIgNBgAhqIgQgBCkDACABIAJqIgRBgAhqKQMAhTcDACADQYgIaiIFIAUpAwAgBEGICGopAwCFNwMAIANBkAhqIgUgBSkDACAEQZAIaikDAIU3AwAgA0GYCGoiAyADKQMAIARBmAhqKQMAhTcDACACQSBqIgINAAsLTwEBfyOAgICAAEEQayICJICAgIAAIAIgADYCDCACIAE2AghBACgCgIiAgAAhACACKAIMQQAgAigCCCAAEYCAgIAAABogAkEQaiSAgICAAAsgAAJAIABFDQBBACgC0I6AgABFDQAgACABEI2AgIAACwv8AwEJfyOAgICAAEGQEGsiAiSAgICAAAJAIABFDQAgAUUNACACQYgIaiABKAIAIAEoAhRBCnRqQYB4akGACBCFgICAABoCQCABKAIYIgNBAkkNACABKAIUIgRBCnQhBSAEQQt0IAEoAgBqQYB4aiEGQQEhBwNAQQAhCANAIAJBiAhqIAhqIgQgBCkDACAGIAhqIgkpAwCFNwMAIARBCGoiCiAKKQMAIAlBCGopAwCFNwMAIARBEGoiCiAKKQMAIAlBEGopAwCFNwMAIARBGGoiBCAEKQMAIAlBGGopAwCFNwMAIAhBIGoiCEGACEcNAAsgBiAFaiEGIAdBAWoiByADRw0ACwtBACEEA0AgAiACQYgIaiAEaikDADcDiBAgAiAEaiACQYgQakEIEIWAgIAAGiAEQQhqIgRBgAhHDQALIAAoAgAgACgCBCACQYAIEJ2AgIAAGgJAAkACQEEAKALQjoCAAEUNACACQYgIakGACBCNgICAAEEAKALQjoCAAA0BCyABKAIMQQp0IQggASgCACEEDAELIAJBgAgQjYCAgAAgASgCDEEKdCEIIAEoAgAiBEUNAEEAKALQjoCAAEUNACAEIAgQjYCAgAALAkAgACgCQCIJRQ0AIAQgCCAJEYGAgIAAAAwBCyAEEIiAgIAACyACQZAQaiSAgICAAAvfAQMBfwF+AX8CQAJAIAEoAgANAAJAIAEtAAgiBA0AIAEoAgxBf2ohA0IAIQUMAgsgACgCECAEbCEEIAEoAgwhAQJAIANFDQAgASAEakF/aiEDQgAhBQwCCyAEIAFFayEDQgAhBQwBCyAAKAIQIQQgACgCFCEGAkACQCADRQ0AIAYgBEF/c2ogASgCDGohAwwBCyAGIARrIAEoAgxFayEDC0IAIQUgAS0ACCIBQQNGDQAgBCABQQFqbK0hBQsgBSADQX9qrXwgAq0iBSAFfkIgiCADrX5CIIh9IAA1AhSCpwuHBAEFfyOAgICAAEHQAGsiASSAgICAAEFnIQICQCAARQ0AIAAoAhhFDQACQCAAKAIIRQ0AQQEhA0EAIQQDQCADIQJBACEDAkAgAkUNAEEAIQUDQCABQcAAakEIaiICQQA6AAAgAUEANgJMIAFBMGpBCGogAikCADcDACABIAQ2AkAgASAFNgJEIAEgASkCQDcDMCAAIAFBMGoQloCAgAAgBUEBaiIFIAAoAhgiA0kNAAsCQCADDQBBACEDDAELQQAhBQNAIAJBAToAACABQQA2AkwgAUEgakEIaiACKQIANwMAIAEgBDYCQCABIAU2AkQgASABKQJANwMgIAAgAUEgahCWgICAACAFQQFqIgUgACgCGCIDSQ0ACwJAIAMNAEEAIQMMAQtBACEFA0AgAkECOgAAIAFBADYCTCABQRBqQQhqIAIpAgA3AwAgASAENgJAIAEgBTYCRCABIAEpAkA3AxAgACABQRBqEJaAgIAAIAVBAWoiBSAAKAIYIgNJDQALAkAgAw0AQQAhAwwBC0EAIQUDQCACQQM6AAAgAUEANgJMIAFBCGogAikCADcDACABIAQ2AkAgASAFNgJEIAEgASkCQDcDACAAIAEQloCAgAAgBUEBaiIFIAAoAhgiA0kNAAsLIARBAWoiBCAAKAIISQ0ACwtBACECCyABQdAAaiSAgICAACACC6wCAQN/AkAgAA0AQWcPCwJAIAAoAgANAEF/DwtBfiEBAkAgACgCBEEESQ0AAkAgACgCCA0AQW4hASAAKAIMDQELIAAoAhQhAgJAIAAoAhANAEFtQXogAhsPC0F6IQEgAkEISQ0AAkAgACgCGA0AQWwhASAAKAIcDQELAkAgACgCIA0AQWshASAAKAIkDQELQXIhASAAKAIsIgJBCEkNAEFxIQEgAkGAgIABSw0AQXIhASACIAAoAjAiA0EDdEkNAAJAIAAoAigNAEF0DwsCQCADDQBBcA8LQW8hASADQf///wdLDQACQCAAKAI0IgINAEFkDwtBYyEBIAJB////B0sNACAAKAJAIQICQAJAIAAoAjxFDQAgAg0BQWkPC0FoIQEgAg0BC0EAIQELIAEL9gIBB38jgICAgABBkAhrIgIkgICAgAACQCABKAIYRQ0AIABBxABqIQMgAEHAAGohBEEAIQVBACEGA0AgAkEANgKICCAEIAJBiAhqQQQQhYCAgAAaIAIgBjYCiAggAyACQYgIakEEEIWAgIAAGiACQYAIIABByAAQnYCAgAAaIAEoAgAgASgCFCAFbGohB0EAIQgDQCACQYgIaiACIAhqQQgQhYCAgAAaIAcgCGogAikDiAg3AwAgCEEIaiIIQYAIRw0ACyACQQE2AogIIAQgAkGICGpBBBCFgICAABogAkGACCAAQcgAEJ2AgIAAGiABKAIAIAEoAhQgBWxqQYAIaiEHQQAhCANAIAJBiAhqIAIgCGpBCBCFgICAABogByAIaiACKQOICDcDACAIQQhqIghBgAhHDQALIAVBgAhqIQUgBkEBaiIGIAEoAhhJDQALCwJAQQAoAtCOgIAARQ0AIAJBgAgQjYCAgAALIAJBkAhqJICAgIAAC4QGAQF/I4CAgIAAQYACayIDJICAgIAAAkAgAEUNACABRQ0AIANBCGpBwAAQmYCAgAAaIAMgASgCMDYC/AEgA0EEaiADQfwBakEEEIWAgIAAGiADQQhqIANBBGpBBBCagICAABogAyABKAIENgL8ASADQQRqIANB/AFqQQQQhYCAgAAaIANBCGogA0EEakEEEJqAgIAAGiADIAEoAiw2AvwBIANBBGogA0H8AWpBBBCFgICAABogA0EIaiADQQRqQQQQmoCAgAAaIAMgASgCKDYC/AEgA0EEaiADQfwBakEEEIWAgIAAGiADQQhqIANBBGpBBBCagICAABogAyABKAI4NgL8ASADQQRqIANB/AFqQQQQhYCAgAAaIANBCGogA0EEakEEEJqAgIAAGiADIAI2AvwBIANBBGogA0H8AWpBBBCFgICAABogA0EIaiADQQRqQQQQmoCAgAAaIAMgASgCDDYC/AEgA0EEaiADQfwBakEEEIWAgIAAGiADQQhqIANBBGpBBBCagICAABoCQCABKAIIIgJFDQAgA0EIaiACIAEoAgwQmoCAgAAaIAEtAERBAXFFDQAgASgCCCABKAIMEI2AgIAAIAFBADYCDAsgAyABKAIUNgL8ASADQQRqIANB/AFqQQQQhYCAgAAaIANBCGogA0EEakEEEJqAgIAAGgJAIAEoAhAiAkUNACADQQhqIAIgASgCFBCagICAABoLIAMgASgCHDYC/AEgA0EEaiADQfwBakEEEIWAgIAAGiADQQhqIANBBGpBBBCagICAABoCQCABKAIYIgJFDQAgA0EIaiACIAEoAhwQmoCAgAAaIAEtAERBAnFFDQAgASgCGCABKAIcEI2AgIAAIAFBADYCHAsgAyABKAIkNgL8ASADQQRqIANB/AFqQQQQhYCAgAAaIANBCGogA0EEakEEEJqAgIAAGgJAIAEoAiAiAkUNACADQQhqIAIgASgCJBCagICAABoLIANBCGogAEHAABCcgICAABoLIANBgAJqJICAgIAAC+IBAQR/I4CAgIAAQdAAayICJICAgIAAQWchAwJAIABFDQAgAUUNACAAIAE2AihBaiEDIAAoAgwiBEH///8BSw0AIARBCnQhBAJAAkAgASgCPCIFRQ0AIAAgBCAFEYKAgIAAABogACgCACEEDAELIAAgBBCHgICAACIENgIACyAERQ0AIAIgASAAKAIgEJSAgIAAQQAhAwJAQQAoAtCOgIAARQ0AIAJBwABqQQgQjYCAgAALIAIgABCTgICAAEEAKALQjoCAAEUNACACQcgAEI2AgIAACyACQdAAaiSAgICAACADC/EFAwd/An4CfyOAgICAAEGAGGsiAiSAgICAAAJAIABFDQAgASgCACEDAkACQAJAIAAoAiAiBEEBRw0AIAEtAAghBQwBCyABLQAIIQUCQCAEQQJHDQAgAw0AIAVB/wFxQQJJDQELQQAhBkEAIAVB/wFxRUEBdCADGyEDDAELIAJBABCKgICAACACQYAIakEAEIqAgIAAIAIgA603A4AIIAIgBa1C/wGDNwOQCCACIAE1AgQ3A4gIIAIgADUCDDcDmAggAiAANQIINwOgCCACIAA1AiA3A6gIQQEhBgJAIAMgBUH/AXFyIgNFDQAgA0VBAXQhAwwBCyACIAIpA7AIQgF8NwOwCCACIAJBgAhqIAJBgBBqQQAQl4CAgAAgAiACQYAQaiACQYAQakEAEJeAgIAAQQIhA0EAIQULIAMgACgCECIETw0AQX8gACgCFCIHQX9qIAcgASgCBGwgBCAFQf8BcWxqIgggA2oiBCAHcBsgBGohBSAEQQp0IQQDQCAIIANqIgdBf2ogBSAHIAAoAhRwQQFGGyEFAkACQCAGRQ0AAkAgA0H/AHEiBw0AIAIgAikDsAhCAXw3A7AIIAIgAkGACGogAkGAEGpBABCXgICAACACIAJBgBBqIAJBgBBqQQAQl4CAgAALIAJBgBBqIAdBA3RqIQcMAQsgACgCACAFQQp0aiEHCyABIAM2AgwgACABIAcpAwAiCacgCUIgiKcgACgCGHCtIgkgCSABNQIEIgogAS0ACBsgASgCABsiCSAKURCQgICAACELIAAoAgAiByAAKAIUIAmnbEEKdGogC0EKdGohCyAHIARqIQwCQAJAIAAoAgRBEEcNACAHIAVBCnRqIAsgDEEAEJeAgIAADAELIAcgBUEKdGohBwJAIAEoAgANACAHIAsgDEEAEJeAgIAADAELIAcgCyAMQQEQl4CAgAALIARBgAhqIQQgBUEBaiEFIANBAWoiAyAAKAIQSQ0ACwsgAkGAGGokgICAgAAL8xccAX8BfgF/AX4BfwF+AX8BfgF/AX4BfwF+AX8BfgF/AX4BfwJ+AX8BfgF/A34BfwF+AX8BfgF/A34jgICAgABBgBBrIgQkgICAgAAgBEGACGogARCLgICAACAEQYAIaiAAEIyAgIAAIAQgBEGACGoQi4CAgAACQCADRQ0AIAQgAhCMgICAAAtBACEAA0AgBEGACGogAGoiASABQThqIgMpAwAiBSABQRhqIgYpAwAiB3wgB0IBhkL+////H4MgBUL/////D4N+fCIHIAFB+ABqIggpAwCFQiCJIgkgAUHYAGoiCikDACILfCALQgGGQv7///8fgyAJQv////8Pg358IgsgBYVCKIkiBSAHfCAFQv////8PgyAHQgGGQv7///8fg358IgcgCYVCMIkiCSABQShqIgwpAwAiDSABQQhqIg4pAwAiD3wgD0IBhkL+////H4MgDUL/////D4N+fCIPIAFB6ABqIhApAwCFQiCJIhEgAUHIAGoiEikDACITfCATQgGGQv7///8fgyARQv////8Pg358IhMgDYVCKIkiDSAPfCANQv////8PgyAPQgGGQv7///8fg358Ig8gEYVCMIkiESATfCARQv////8PgyATQgGGQv7///8fg358IhMgDYVCAYkiDSABQSBqIhQpAwAiFSABKQMAIhZ8IBZCAYZC/v///x+DIBVC/////w+DfnwiFiABQeAAaiIXKQMAhUIgiSIYIAFBwABqIhkpAwAiGnwgGkIBhkL+////H4MgGEL/////D4N+fCIaIBWFQiiJIhUgFnwgFUL/////D4MgFkIBhkL+////H4N+fCIWfCANQv////8PgyAWQgGGQv7///8fg358IhuFQiCJIhwgAUEwaiIdKQMAIh4gAUEQaiIfKQMAIiB8ICBCAYZC/v///x+DIB5C/////w+DfnwiICABQfAAaiIhKQMAhUIgiSIiIAFB0ABqIgEpAwAiI3wgI0IBhkL+////H4MgIkL/////D4N+fCIjIB6FQiiJIh4gIHwgHkL/////D4MgIEIBhkL+////H4N+fCIgICKFQjCJIiIgI3wgIkL/////D4MgI0IBhkL+////H4N+fCIjfCAcQv////8PgyAjQgGGQv7///8fg358IiQgDYVCKIkiDSAbfCANQv////8PgyAbQgGGQv7///8fg358Ihs3AwAgCCAbIByFQjCJIhs3AwAgASAbICR8IBtC/////w+DICRCAYZC/v///x+DfnwiGzcDACAMIBsgDYVCAYk3AwAgFyAJIAt8IAlC/////w+DIAtCAYZC/v///x+DfnwiCSAjIB6FQgGJIgsgD3wgC0L/////D4MgD0IBhkL+////H4N+fCINIBYgGIVCMIkiD4VCIIkiFnwgCUIBhkL+////H4MgFkL/////D4N+fCIYIAuFQiiJIgsgDXwgC0L/////D4MgDUIBhkL+////H4N+fCIbIBaFQjCJIg03AwAgDiAbNwMAIAogDSAYfCANQv////8PgyAYQgGGQv7///8fg358Ig03AwAgHSANIAuFQgGJNwMAIBAgCSAFhUIBiSIFICB8IAVC/////w+DICBCAYZC/v///x+DfnwiCSARhUIgiSILIA8gGnwgD0L/////D4MgGkIBhkL+////H4N+fCINfCALQv////8PgyANQgGGQv7///8fg358Ig8gBYVCKIkiBSAJfCAFQv////8PgyAJQgGGQv7///8fg358IhEgC4VCMIkiCTcDACAfIBE3AwAgGSAJIA98IAlC/////w+DIA9CAYZC/v///x+DfnwiCTcDACADIAkgBYVCAYk3AwAgISAHIA0gFYVCAYkiBXwgB0IBhkL+////H4MgBUL/////D4N+fCIHICKFQiCJIgkgE3wgCUL/////D4MgE0IBhkL+////H4N+fCILIAWFQiiJIgUgB3wgBUL/////D4MgB0IBhkL+////H4N+fCINIAmFQjCJIgc3AwAgBiANNwMAIBIgByALfCAHQv////8PgyALQgGGQv7///8fg358Igc3AwAgFCAHIAWFQgGJNwMAIABBgAFqIgBBgAhHDQALQQAhAANAIARBgAhqIABqIgEgAUGIA2oiAykDACIFIAFBiAFqIgYpAwAiB3wgB0IBhkL+////H4MgBUL/////D4N+fCIHIAFBiAdqIggpAwCFQiCJIgkgAUGIBWoiCikDACILfCALQgGGQv7///8fgyAJQv////8Pg358IgsgBYVCKIkiBSAHfCAFQv////8PgyAHQgGGQv7///8fg358IgcgCYVCMIkiCSABQYgCaiIMKQMAIg0gAUEIaiIOKQMAIg98IA9CAYZC/v///x+DIA1C/////w+DfnwiDyABQYgGaiIQKQMAhUIgiSIRIAFBiARqIhIpAwAiE3wgE0IBhkL+////H4MgEUL/////D4N+fCITIA2FQiiJIg0gD3wgDUL/////D4MgD0IBhkL+////H4N+fCIPIBGFQjCJIhEgE3wgEUL/////D4MgE0IBhkL+////H4N+fCITIA2FQgGJIg0gAUGAAmoiFCkDACIVIAEpAwAiFnwgFkIBhkL+////H4MgFUL/////D4N+fCIWIAFBgAZqIhcpAwCFQiCJIhggAUGABGoiGSkDACIafCAaQgGGQv7///8fgyAYQv////8Pg358IhogFYVCKIkiFSAWfCAVQv////8PgyAWQgGGQv7///8fg358IhZ8IA1C/////w+DIBZCAYZC/v///x+DfnwiG4VCIIkiHCABQYADaiIdKQMAIh4gAUGAAWoiHykDACIgfCAgQgGGQv7///8fgyAeQv////8Pg358IiAgAUGAB2oiISkDAIVCIIkiIiABQYAFaiIBKQMAIiN8ICNCAYZC/v///x+DICJC/////w+DfnwiIyAehUIoiSIeICB8IB5C/////w+DICBCAYZC/v///x+DfnwiICAihUIwiSIiICN8ICJC/////w+DICNCAYZC/v///x+DfnwiI3wgHEL/////D4MgI0IBhkL+////H4N+fCIkIA2FQiiJIg0gG3wgDUL/////D4MgG0IBhkL+////H4N+fCIbNwMAIAggGyAchUIwiSIbNwMAIAEgGyAkfCAbQv////8PgyAkQgGGQv7///8fg358Ihs3AwAgDCAbIA2FQgGJNwMAIBcgCSALfCAJQv////8PgyALQgGGQv7///8fg358IgkgIyAehUIBiSILIA98IAtC/////w+DIA9CAYZC/v///x+DfnwiDSAWIBiFQjCJIg+FQiCJIhZ8IAlCAYZC/v///x+DIBZC/////w+DfnwiGCALhUIoiSILIA18IAtC/////w+DIA1CAYZC/v///x+DfnwiGyAWhUIwiSINNwMAIA4gGzcDACAKIA0gGHwgDUL/////D4MgGEIBhkL+////H4N+fCINNwMAIB0gDSALhUIBiTcDACAQIAkgBYVCAYkiBSAgfCAFQv////8PgyAgQgGGQv7///8fg358IgkgEYVCIIkiCyAPIBp8IA9C/////w+DIBpCAYZC/v///x+DfnwiDXwgC0L/////D4MgDUIBhkL+////H4N+fCIPIAWFQiiJIgUgCXwgBUL/////D4MgCUIBhkL+////H4N+fCIRIAuFQjCJIgk3AwAgHyARNwMAIBkgCSAPfCAJQv////8PgyAPQgGGQv7///8fg358Igk3AwAgAyAJIAWFQgGJNwMAICEgByANIBWFQgGJIgV8IAdCAYZC/v///x+DIAVC/////w+DfnwiByAihUIgiSIJIBN8IAlC/////w+DIBNCAYZC/v///x+DfnwiCyAFhUIoiSIFIAd8IAVC/////w+DIAdCAYZC/v///x+DfnwiDSAJhUIwiSIHNwMAIAYgDTcDACASIAcgC3wgB0L/////D4MgC0IBhkL+////H4N+fCIHNwMAIBQgByAFhUIBiTcDACAAQRBqIgBBgAFHDQALIAIgBBCLgICAACACIARBgAhqEIyAgIAAIARBgBBqJICAgIAAC/0CAgJ/AX4jgICAgABBEGsiAiSAgICAAEF/IQMCQCAARQ0AIAFFDQBBACEDIABBAEHwARCGgICAABogAEGQiICAAEHAABCFgICAABogAkEIaiABQQgQhYCAgAAaIAAgACkDACACKQMIhTcDACACQQhqIAFBCGpBCBCFgICAABogACAAKQMIIAIpAwiFNwMIIAJBCGogAUEQakEIEIWAgIAAGiAAIAApAxAgAikDCIU3AxAgAkEIaiABQRhqQQgQhYCAgAAaIAAgACkDGCACKQMIhTcDGCACQQhqIAFBIGpBCBCFgICAABogACAAKQMgIAIpAwiFNwMgIAJBCGogAUEoakEIEIWAgIAAGiAAIAApAyggAikDCIU3AyggAkEIaiABQTBqQQgQhYCAgAAaIAAgACkDMCACKQMIhTcDMCACQQhqIAFBOGpBCBCFgICAABogAikDCCEEIAAgAS0AADYC5AEgACAEIAApAziFNwM4CyACQRBqJICAgIAAIAML0QEBAn8jgICAgABBwABrIgIkgICAgABBfyEDAkAgAEUNAAJAIAFBv39qQb9/Sw0AIABB8AEQjoCAgAACQCAALQDoAUUNACAAQdgAakJ/NwMACyAAQn83A1AMAQsgAkEAOwAQIAJCADcACCACQQA2AAQgAkEBOgADIAJBgAI7AAEgAiABOgAAIAJBEmpBAEEOEIaAgIAAGiACQSBqQQBBEBCGgICAABogAkEwakEAQRAQhoCAgAAaIAAgAhCYgICAACEDCyACQcAAaiSAgICAACADC6ICAgN/AX5BACEDAkAgAkUNAEF/IQMgAEUNACABRQ0AIAApA1BCAFINAAJAIAAoAuABIgMgAmpBgQFJDQAgAEHgAGoiBCADaiABQYABIANrIgUQhYCAgAAaIAAgACkDQCIGQoABfDcDQCAAQcgAaiIDIAMpAwAgBkL/flatfDcDACAAIAQQm4CAgABBACEDIABBADYC4AEgASAFaiEBIAIgBWsiAkGBAUkNAANAIAAgACkDQCIGQoABfDcDQCAAIAApA0ggBkL/flatfDcDSCAAIAEQm4CAgAAgAUGAAWohASACQYB/aiICQYABSw0ACyAAKALgASEDCyAAIANqQeAAaiABIAIQhYCAgAAaIAAgACgC4AEgAmo2AuABQQAhAwsgAwu1CQICfxR+I4CAgIAAQZABayICJICAgIAAQQAhAwNAIAJBiAFqIAEgA2pBCBCFgICAABogAiADaiACKQOIATcDACADQQhqIgNBgAFHDQALIAApA1BC6/qG2r+19sEfhSEEIAApA0BC0YWa7/rPlIfRAIUhBSAAQdgAaikDAEL5wvibkaOz8NsAhSEGIABByABqKQMAQp/Y+dnCkdqCm3+FIQcgACkDOCEIIAApAzAhCSAAKQMoIQogACkDICELIAApAxghDCAAKQMQIQ0gACkDCCEOIAApAwAhD0Lx7fT4paf9p6V/IRBCq/DT9K/uvLc8IRFCu86qptjQ67O7fyESQoiS853/zPmE6gAhE0EAIQMDQCAQIAYgCCAMfCACIANB6IiAgABqKAIAQQN0aikDAHwiDIVCIIkiBnwiECAIhUIoiSIIIAx8IAIgA0HsiICAAGooAgBBA3RqKQMAfCIUIBMgBSALIA98IAIgA0HQiICAAGooAgBBA3RqKQMAfCIMhUIgiSIFfCIPIAuFQiiJIgsgDHwgAiADQdSIgIAAaigCAEEDdGopAwB8IhUgBYVCMIkiBSAPfCIPIAuFQgGJIgt8IAIgA0GIiYCAAGooAgBBA3RqKQMAfCIMIBEgBCAJIA18IAIgA0HgiICAAGooAgBBA3RqKQMAfCINhUIgiSIEfCIRIAmFQiiJIgkgDXwgAiADQeSIgIAAaigCAEEDdGopAwB8Ig0gBIVCMIkiFoVCIIkiBCASIAcgCiAOfCACIANB2IiAgABqKAIAQQN0aikDAHwiDoVCIIkiB3wiEiAKhUIoiSIKIA58IAIgA0HciICAAGooAgBBA3RqKQMAfCIOIAeFQjCJIgcgEnwiF3wiEiALhUIoiSILIAx8IAIgA0GMiYCAAGooAgBBA3RqKQMAfCIMIASFQjCJIgQgEnwiEiALhUIBiSELIBQgBoVCMIkiBiAQfCIQIAiFQgGJIgggDXwgAiADQYCJgIAAaigCAEEDdGopAwB8Ig0gB4VCIIkiByAPfCIPIAiFQiiJIgggDXwgAiADQYSJgIAAaigCAEEDdGopAwB8Ig0gB4VCMIkiByAPfCITIAiFQgGJIQggFiARfCIPIAmFQgGJIgkgDnwgAiADQfiIgIAAaigCAEEDdGopAwB8Ig4gBYVCIIkiBSAQfCIQIAmFQiiJIgkgDnwgAiADQfyIgIAAaigCAEEDdGopAwB8Ig4gBYVCMIkiBSAQfCIQIAmFQgGJIQkgFyAKhUIBiSIKIBV8IAIgA0HwiICAAGooAgBBA3RqKQMAfCIRIAaFQiCJIgYgD3wiFCAKhUIoiSIKIBF8IAIgA0H0iICAAGooAgBBA3RqKQMAfCIPIAaFQjCJIgYgFHwiESAKhUIBiSEKIANBwABqIgNBgAZHDQALIAAgDyAAKQMAhSAThTcDACAAIA4gACkDCIUgEoU3AwggACANIAApAxCFIBGFNwMQIAAgDCAAKQMYhSAQhTcDGCAAIAsgACkDIIUgBYU3AyAgACAKIAApAyiFIAeFNwMoIAAgCSAAKQMwhSAEhTcDMCAAIAggACkDOIUgBoU3AzggAkGQAWokgICAgAALrAQDAn8CfgF/I4CAgIAAQdAAayIDJICAgIAAIANBOGpCADcDACADQTBqQgA3AwAgA0EoakIANwMAIANBIGpCADcDACADQRhqQgA3AwAgA0EQakIANwMAIANCADcDCCADQgA3AwBBfyEEAkAgAEUNACABRQ0AIAAoAuQBIAJLDQAgACkDUEIAUg0AIAAgACkDQCIFIAAoAuABIgKtfCIGNwNAIABByABqIgQgBCkDACAGIAVUrXw3AwACQCAALQDoAUUNACAAQdgAakJ/NwMACyAAQn83A1BBACEEIABB4ABqIgcgAmpBAEGAASACaxCGgICAABogACAHEJuAgIAAIAMgACkDADcDSCADIANByABqQQgQhYCAgAAaIAMgACkDCDcDSCADQQhyIANByABqQQgQhYCAgAAaIAMgACkDEDcDSCADQRBqIANByABqQQgQhYCAgAAaIAMgACkDGDcDSCADQRhqIANByABqQQgQhYCAgAAaIAMgACkDIDcDSCADQSBqIANByABqQQgQhYCAgAAaIAMgACkDKDcDSCADQShqIANByABqQQgQhYCAgAAaIAMgACkDMDcDSCADQTBqIANByABqQQgQhYCAgAAaIAMgACkDODcDSCADQThqIANByABqQQgQhYCAgAAaIAEgAyAAKALkARCFgICAABogA0HAABCOgICAACAHQYABEI6AgIAAIABBwAAQjoCAgAALIANB0ABqJICAgIAAIAQLxAYBBH8jgICAgABBsAVrIgQkgICAgAAgBEEANgKMASAEIAE2AoADIARBjAFqIARBgANqQQQQhYCAgAAaAkACQCABQcAASw0AQX8hBSAEQZABaiABEJmAgIAAQQBIDQEgBEGQAWogBEGMAWpBBBCagICAAEEASA0BIARBkAFqIAIgAxCagICAAEEASA0BIARBkAFqIAAgARCcgICAACEFDAELIARBADsAkAMgBEIANwCIAyAEQsCAhAg3AIADIARBkgNqQQBBDhCGgICAABogBEGgA2pBAEEQEIaAgIAAGiAEQbADakEAQRAQhoCAgAAaQX8hBSAEQZABaiAEQYADahCYgICAAEEASA0AIARBkAFqIARBjAFqQQQQmoCAgABBAEgNACAEQZABaiACIAMQmoCAgABBAEgNACAEQZABaiAEQcAAakHAABCcgICAAEEASA0AIAAgBEHAAGpBIBCFgICAABogAEEgaiEDAkAgAUFgaiIBQcEASQ0AIARBoAVqIQAgBEHwBGpBIGohBiAEQYIFaiEHA0AgBCAEQcAAakHAABCFgICAABogBEEAOwCABSAEQgA3APgEIARCwICECDcA8AQgB0EAQQ4QhoCAgAAaIAZBAEEQEIaAgIAAGiAAQQBBEBCGgICAABoCQAJAIARBgANqIARB8ARqEJiAgIAAQQBIDQAgBEGAA2ogBEHAABCagICAAEF/Sg0BCyAEQYADakHwARCOgICAAEF/IQUMAwsgBEGAA2ogBEHAAGpBwAAQnICAgAAhAiAEQYADakHwARCOgICAAAJAIAJBAE4NAEF/IQUMAwsgAyAEQcAAakEgEIWAgIAAGiADQSBqIQMgAUFgaiIBQcAASw0ACwsgBCAEQcAAakHAABCFgICAABoCQAJAIARBgANqIAEQmYCAgABBAEgNACAEQYADaiAEQcAAEJqAgIAAQX9KDQELIARBgANqQfABEI6AgIAADAELIARBgANqIARBwABqIAEQnICAgAAhAiAEQYADakHwARCOgICAAEF/IQUgAkEASA0AIAMgBEHAAGogARCFgICAABpBACEFCyAEQZABakHwARCOgICAACAEQbAFaiSAgICAACAFCwviBgIAQYAIC9AGAwAAAAAAAAAAAAAAAAAAAAjJvPNn5glqO6fKhIWuZ7sr+JT+cvNuPPE2HV869U+l0YLmrX9SDlEfbD4rjGgFm2u9Qfur2YMfeSF+ExnN4FsAAAAAAQAAAAIAAAADAAAABAAAAAUAAAAGAAAABwAAAAgAAAAJAAAACgAAAAsAAAAMAAAADQAAAA4AAAAPAAAADgAAAAoAAAAEAAAACAAAAAkAAAAPAAAADQAAAAYAAAABAAAADAAAAAAAAAACAAAACwAAAAcAAAAFAAAAAwAAAAsAAAAIAAAADAAAAAAAAAAFAAAAAgAAAA8AAAANAAAACgAAAA4AAAADAAAABgAAAAcAAAABAAAACQAAAAQAAAAHAAAACQAAAAMAAAABAAAADQAAAAwAAAALAAAADgAAAAIAAAAGAAAABQAAAAoAAAAEAAAAAAAAAA8AAAAIAAAACQAAAAAAAAAFAAAABwAAAAIAAAAEAAAACgAAAA8AAAAOAAAAAQAAAAsAAAAMAAAABgAAAAgAAAADAAAADQAAAAIAAAAMAAAABgAAAAoAAAAAAAAACwAAAAgAAAADAAAABAAAAA0AAAAHAAAABQAAAA8AAAAOAAAAAQAAAAkAAAAMAAAABQAAAAEAAAAPAAAADgAAAA0AAAAEAAAACgAAAAAAAAAHAAAABgAAAAMAAAAJAAAAAgAAAAgAAAALAAAADQAAAAsAAAAHAAAADgAAAAwAAAABAAAAAwAAAAkAAAAFAAAAAAAAAA8AAAAEAAAACAAAAAYAAAACAAAACgAAAAYAAAAPAAAADgAAAAkAAAALAAAAAwAAAAAAAAAIAAAADAAAAAIAAAANAAAABwAAAAEAAAAEAAAACgAAAAUAAAAKAAAAAgAAAAgAAAAEAAAABwAAAAYAAAABAAAABQAAAA8AAAALAAAACQAAAA4AAAADAAAADAAAAA0AAAAAAAAAAAAAAAEAAAACAAAAAwAAAAQAAAAFAAAABgAAAAcAAAAIAAAACQAAAAoAAAALAAAADAAAAA0AAAAOAAAADwAAAA4AAAAKAAAABAAAAAgAAAAJAAAADwAAAA0AAAAGAAAAAQAAAAwAAAAAAAAAAgAAAAsAAAAHAAAABQAAAAMAAAAAQdAOCwQBAAAA";
let argonMod = null, argonState = 0, kdfMs = 0;   // kdfMs: Dauer der letzten Argon2-Rechnung, nur fürs Diagnoseprotokoll   // 0 = unbekannt, 1 = bereit, -1 = nicht verfügbar
function argonRun(mod, pwb, salt, m, t, p) {
  // Eingaben prüfen, bevor Speicher wächst oder etwas kopiert wird: Salz 8 bis 64 Bytes, Passwort höchstens 4096 (wie im C-Teil)
  if (!(salt instanceof Uint8Array) || salt.length < 8 || salt.length > 64 || !(pwb instanceof Uint8Array) || pwb.length > 4096) throw new Error("argon2-eingabe");
  // Nur die Werte, die Chiffre wirklich nutzt: Tresore mit 64 MiB und 6 (seit 1.45.38) oder 3 Durchläufen, dazu der Selbsttest mit 8 KiB
  // und 1 Durchlauf (ohne ihn ließe sich der Rechenkern nicht prüfen). Alles andere wird abgelehnt, bevor Speicher angefordert wird.
  if (p !== 1 || !((m === 65536 && (t === 6 || t === 3)) || (m === 8 && t === 1))) throw new Error("argon2-parameter");
  const x = new WebAssembly.Instance(mod, {}).exports;   // frische Instanz je Aufruf: der Speicher wird danach freigegeben
  let u8 = null, io = 0, need = 0, ok = false;
  try {
    const mp = 4 * p * Math.floor(m / (4 * p));
    need = x.mem_base() + mp * 1024; const have = x.memory.buffer.byteLength;
    if (need > have) x.memory.grow(Math.ceil((need - have) / 65536));
    io = x.io_ptr(); u8 = new Uint8Array(x.memory.buffer);
    u8.fill(0, io, io + 4352); u8.set(pwb, io); u8.set(salt, io + 4096);
    if (x.argon2id(pwb.length, salt.length, t, m, p, 32) !== 0) throw new Error("argon2");
    const out = u8.slice(io + 4160, io + 4192);   // Kopie; das Original löscht gleich das finally
    ok = true; return out;
  } finally {
    // Passwort, Salz und Ergebnis im Eingabebereich überschreiben, auch nach einem Fehler oder Abbruch der Rechnung.
    // Den Arbeitsspeicher (die 64 MiB) löscht der C-Teil nach einer erfolgreichen Rechnung selbst (finalize → free_memory → clear_internal_memory).
    // Auf Fehlerwegen nach dem Anlegen tut er das nicht (argon2_ctx kehrt dann vor finalize zurück, ebenso bei einem Abbruch der WebAssembly-Ausführung):
    // dann löschen wir ihn hier.
    if (u8) { u8.fill(0, io, io + 4352); if (!ok) u8.fill(0, x.mem_base(), Math.min(need, u8.length)); }
  }
}
async function argonReady() {
  if (argonState) return argonState === 1;
  try {
    if (typeof WebAssembly !== "object") throw new Error("kein WebAssembly");
    const mod = await WebAssembly.compile(ub64(ARGON_B64));
    const t = argonRun(mod, enc.encode("password"), enc.encode("somesalt"), 8, 1, 1);
    if (Array.from(t, x => x.toString(16).padStart(2, "0")).join("") !== ARGON_KAT) throw new Error("Selbsttest");
    argonMod = mod; argonState = 1;
  } catch (e) { argonMod = null; argonState = -1; }
  return argonState === 1;
}
/* Die Rechnung läuft in einem eigenen Thread (argon-worker.js), damit die Oberfläche beim Entsperren nicht einfriert. Der Thread bekommt nur Modul, Passwort-Bytes und Salz,
   hat weder Netz noch Speicher und wird danach beendet. Klappt etwas nicht (kein Worker, Fehler, falsches Ergebnis im Selbsttest), rechnet die Seite selbst, wie bisher.
   Nach einer Zeitüberschreitung nicht: dann wird mit einer Meldung abgebrochen. Welche Werte erlaubt sind, regelt A2_PROFILES (validVault). */
let workerOk = null, kdfVia = "";   // workerOk: null = noch nicht geprüft
let argonWorkerMs = 60000;   // länger rechnet kein normales Entsperren, auch nicht auf langsamen Geräten
function argonViaWorker(mod, pwb, salt, m, t, p) {
  return new Promise((resolve, reject) => {
    let w, done = false, timer;
    const end = (fn, v) => { if (done) return; done = true; clearTimeout(timer); try { w.terminate(); } catch (e) {} fn(v); };
    try { w = new Worker("argon-worker.js"); } catch (e) { reject(e); return; }
    w.onmessage = ev => { const d = ev.data; if (d && d.ok === true && d.out instanceof Uint8Array && d.out.length === 32) end(resolve, d.out); else end(reject, new Error("worker")); };
    w.onerror = () => end(reject, new Error("worker"));
    w.onmessageerror = () => end(reject, new Error("worker"));
    timer = setTimeout(() => end(reject, new Error("worker-zeit")), argonWorkerMs);
    try { w.postMessage({ mod, pwb, salt, m, t, p }); } catch (e) { end(reject, e); }
  });
}
async function workerSelfTest() {
  try {
    if (typeof Worker !== "function") return false;
    const out = await argonViaWorker(argonMod, enc.encode("password"), enc.encode("somesalt"), 8, 1, 1);
    return Array.from(out, x => x.toString(16).padStart(2, "0")).join("") === ARGON_KAT;
  } catch (e) { return false; }
}
async function argonKey(pw, meta) {
  // Werte, die Chiffre nie geschrieben hat (Tresor von Hand verändert): verständlich abbrechen, ohne zu rechnen. Kein Fehlversuch, der Tresor bleibt unverändert.
  if (!A2_PROFILES.some(([m, t, p]) => meta.m === m && meta.t === t && meta.p === p)) {
    const e = new Error(tr("Dieser Tresor nutzt Einstellungen, die Chiffre nicht kennt. Er wird nicht geöffnet und bleibt unverändert."));
    e.kdf = true; throw e;
  }
  if (!await argonReady()) throw new Error("kein Argon2");
  let pwb = enc.encode(pw);
  if (pwb.length > 4096) {   // nur für sehr lange Passwörter: vorher auf 64 Bytes kürzen (wie bisher), danach die vollen Bytes überschreiben
    const full = pwb;
    try { pwb = new Uint8Array(await crypto.subtle.digest("SHA-512", full)); } finally { full.fill(0); }
  }
  const salt = ub64(meta.salt);
  // ungültiges Salz gar nicht erst an den Thread geben: ein Fehlschlag dort würde ihn für die Sitzung abschalten
  if (salt.length < 8 || salt.length > 64) { pwb.fill(0); throw new Error("argon2-salz"); }
  let raw = null;
  const t0 = performance.now();
  try {
    if (workerOk === null) workerOk = await workerSelfTest();
    if (workerOk) {
      try { raw = await argonViaWorker(argonMod, pwb, salt, meta.m, meta.t, meta.p); kdfVia = "worker"; }
      catch (e) {
        diag("kdf-worker-fehlgeschlagen", String(e && e.message || e).slice(0, 30));
        // Zeitüberschreitung: nicht noch einmal auf der Seite rechnen, die würde genauso lange einfrieren. Abbrechen mit Meldung.
        if (e && e.message === "worker-zeit") {
          const te = new Error(tr("Das Entschlüsseln hat zu lange gedauert und wurde abgebrochen. Versuche es noch einmal."));
          te.kdf = true;   // so steht die Meldung auch auf dem Sperrbildschirm; ein Fehlversuch ist es nicht
          throw te;
        }
        workerOk = false;
      }
    }
    if (!raw) {
      // Rückfall: die Rechnung blockiert kurz. Vorher zeichnen lassen, damit „Einen Moment …“ sichtbar ist.
      await new Promise(r => { let d = false; const go = () => { if (!d) { d = true; r(); } }; requestAnimationFrame(() => setTimeout(go, 0)); setTimeout(go, 80); });
      raw = argonRun(argonMod, pwb, salt, meta.m, meta.t, meta.p); kdfVia = "main";
    }
    kdfMs = Math.round(performance.now() - t0);
    return await crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["encrypt", "decrypt"]);
  } finally { pwb.fill(0); if (raw) raw.fill(0); }
}
function keyFor(pw, m) { return m.v === 2 ? argonKey(pw, m) : deriveKey(pw, ub64(m.salt), m.iter); }
/* Umlaute und Akzente gibt es in zwei technischen Schreibweisen (ein Zeichen „ü“ oder „u“ plus Pünktchen), die gleich aussehen.
   Eingefügte Passwörter (Mac, Passwortmanager) haben manchmal die andere. Verschlüsselt wird weiter genau mit dem, was eingegeben wurde;
   nur wenn das nicht passt, wird zusätzlich die andere Schreibweise desselben Passworts probiert. Für Passwörter ohne solche Zeichen ändert sich nichts. */
function pwAlt(pw) {
  try { const c = pw.normalize("NFC"); if (c !== pw) return c; const d = pw.normalize("NFD"); if (d !== pw) return d; } catch (e) {}
  return null;
}
async function unsealPw(pw, v) {   // { k, data, pw } mit der passenden Schreibweise, null = falsches Passwort; technische Fehler werden geworfen
  const one = async p => { const k = await keyFor(p, v); try { return { k, data: await unseal(k, v), pw: p }; } catch (e) { return null; } };
  const r = await one(pw); if (r) return r;
  const alt = pwAlt(pw);
  return alt ? one(alt) : null;
}
function metaOf(v) { return v.v === 2 ? { v: 2, kdf: "argon2id", m: v.m, t: v.t, p: v.p, salt: v.salt } : { v: 1, iter: v.iter, salt: v.salt }; }
async function freshMeta() {
  const salt = b64(crypto.getRandomValues(new Uint8Array(16)));
  if (await argonReady()) return { v: 2, kdf: "argon2id", m: A2.m, t: A2.t, p: A2.p, salt };
  // Kein stiller Rückfall auf das schwächere PBKDF2: neue Tresore, neue Passwörter und Sicherungen nur mit Argon2id.
  // Bestehende ältere Tresore lassen sich weiter öffnen (keyFor), sie werden nur nicht neu so angelegt.
  const err = new Error(tr("Die sichere Schlüsselableitung (Argon2id) läuft auf diesem Gerät nicht. Chiffre legt deshalb nichts mit schwächerem Schutz an."));
  err.kdf = true;
  throw err;
}
/* Bei v2 sind die Kopfwerte als zusätzliche Daten an die Verschlüsselung gebunden (AAD): Ändert jemand m, t, p oder salt, schlägt die Entschlüsselung fehl. */
function vaultAad(m) { return enc.encode("chiffre-vault-v2|" + m.kdf + "|" + m.m + "|" + m.t + "|" + m.p + "|" + m.salt); }
/* Tresor und Sicherung auf 16-KiB-Stufen auffüllen, damit die Größe nicht verrät, wie viel drinsteht.
   Aufgefüllt wird mit Leerzeichen: JSON.parse überliest sie, alte Tresore und ältere App-Versionen bleiben verträglich. */
const PAD_BLOCK = 16 * 1024;
function padVaultPlaintext(bytes) {
  const size = Math.max(PAD_BLOCK, Math.ceil(bytes.length / PAD_BLOCK) * PAD_BLOCK);
  const padded = new Uint8Array(size);
  padded.set(bytes);
  padded.fill(0x20, bytes.length);
  return padded;
}
async function seal(key, obj, meta) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const alg = { name: "AES-GCM", iv };
  if (meta && meta.v === 2) alg.additionalData = vaultAad(meta);
  const ct = await crypto.subtle.encrypt(alg, key, padVaultPlaintext(enc.encode(JSON.stringify(obj))));
  return Object.assign({}, meta, { iv: b64(iv), ct: b64(new Uint8Array(ct)) });
}
async function unseal(key, vault) {
  const alg = { name: "AES-GCM", iv: ub64(vault.iv) };
  if (vault.v === 2) alg.additionalData = vaultAad(vault);
  const pt = await crypto.subtle.decrypt(alg, key, ub64(vault.ct));
  return JSON.parse(dec.decode(pt));
}
// Argon2id nur mit den Werten, die Chiffre selbst je geschrieben hat: 64 MiB, 1 Lane, 6 Durchläufe (seit 1.45.39) oder 3 (1.45.37/38).
// Eine Sicherung mit anderen Werten wird abgelehnt, bevor gerechnet wird: Eine manipulierte Datei kann so nicht mehr Speicher und Zeit verlangen als ein normales Entsperren.
const A2_PROFILES = [[65536, 6, 1], [65536, 3, 1]];
// Länge in Bytes, wenn s gültiges Base64 ist, sonst -1 (wird geprüft, bevor irgendetwas dekodiert oder gerechnet wird)
function b64Bytes(s) {
  if (typeof s !== "string" || s.length % 4 !== 0 || !/^[A-Za-z0-9+/]*={0,2}$/.test(s)) return -1;
  return s.length / 4 * 3 - (s.endsWith("==") ? 2 : s.endsWith("=") ? 1 : 0);
}
function validVault(o) {
  if (!o || !["salt", "iv", "ct"].every(k => typeof o[k] === "string" && o[k].length > 0)) return false;
  const sl = b64Bytes(o.salt);
  if (sl < 8 || sl > 64 || b64Bytes(o.iv) !== 12) return false;   // Salz 8 bis 64 Bytes (Chiffre schreibt 16), IV genau 12
  if (o.v === 1) return Number.isInteger(o.iter) && o.iter >= 1000 && o.iter <= 600000;   // alle Versionen nutzten 600.000
  if (o.v === 2) return o.kdf === "argon2id" && A2_PROFILES.some(([m, t, p]) => o.m === m && o.t === t && o.p === p);
  return false;
}
const NOTE_COLORS = [["red", "Rot"], ["orange", "Orange"], ["yellow", "Gelb"], ["green", "Grün"], ["blue", "Blau"], ["violet", "Violett"]];
function isHexColor(c) { return typeof c === "string" && /^#[0-9a-f]{6}$/.test(c); }
// feste Farbe ("blue") oder eigene Farbe als Hex-Wert ("#86b817", Erweitert)
function cleanColor(c) { if (typeof c === "string" && isHexColor(c.toLowerCase())) return c.toLowerCase(); return NOTE_COLORS.some(x => x[0] === c) ? c : ""; }
function colorName(c) { const e = NOTE_COLORS.find(([id]) => id === c); return e ? tr(e[1]) : isHexColor(c) ? tr("Eigene Farbe") : ""; }
/* Zeichnungen: Striche in einer festen Fläche von 1000 x 1200, ganzzahlig, als Teil der Notiz (verschlüsselt wie der Text) */
const DRAW_W = 1000, DRAW_H = 1200;
const DRAW_COLORS = ["", "#e53935", "#1e88e5", "#43a047", "#fb8c00"];   // 0 = Tinte, folgt dem Design (hell/dunkel)
const DRAW_NAMES = ["Tinte", "Rot", "Blau", "Grün", "Orange"];
const DRAW_WIDTHS = [4, 9, 20];
const DRAW_WNAMES = ["Dünn", "Mittel", "Dick"];
function cleanDraw(d) {
  if (!d || !Array.isArray(d.s)) return null;
  const out = []; let total = 0;
  for (const s of d.s.slice(0, 3000)) {
    if (!s || !Array.isArray(s.p)) continue;
    const c = Number.isInteger(s.c) && s.c >= 0 && s.c < DRAW_COLORS.length ? s.c : 0;
    const w = Number.isInteger(s.w) && s.w >= 0 && s.w < DRAW_WIDTHS.length ? s.w : 1;
    const p = [];
    for (let i = 0; i + 1 < s.p.length && p.length < 8000; i += 2) {
      const x = s.p[i], y = s.p[i + 1];
      if (typeof x !== "number" || typeof y !== "number" || !Number.isFinite(x) || !Number.isFinite(y)) continue;
      p.push(Math.max(0, Math.min(DRAW_W, Math.round(x))), Math.max(0, Math.min(DRAW_H, Math.round(y))));
    }
    if (p.length >= 2) { total += p.length; if (total > 200000) break; out.push({ c, w, p }); }
  }
  return out.length ? { s: out } : null;
}
function cleanCk(c) {   // gemerkte Reihenfolge der Listenpunkte: { o: ["Stufe|Text#n", ...] }
  if (!c || typeof c !== "object" || !Array.isArray(c.o)) return null;
  const o = c.o.filter(x => typeof x === "string" && x.length <= 600).slice(0, 400);
  return o.length ? { o } : null;
}
function cleanImgIds(a) {
  if (!Array.isArray(a)) return [];
  const out = [];
  for (const x of a) if (typeof x === "string" && /^[A-Za-z0-9_-]{6,64}$/.test(x) && !out.includes(x) && out.length < 20) out.push(x);
  return out;
}
/* Frühere Fassungen einer Notiz (neueste zuerst) und Verweise auf andere Notizen (nur Kennungen). Beides liegt
   mit der Notiz verschlüsselt im Tresor. */
const HIST_MAX = 5, HIST_GAP = 10 * 60 * 1000, HIST_TEXT_MAX = 100000, LINK_MAX = 20;
function cleanHist(a) {
  if (!Array.isArray(a)) return [];
  return a.filter(v => v && typeof v.text === "string" && v.text.length <= HIST_TEXT_MAX && Number.isFinite(v.t) && Number.isFinite(v.at))
    .slice(0, HIST_MAX).map(v => ({ t: v.t, at: v.at, text: v.text }));
}
function cleanLinks(a, self) {   // [{ i: Kennung der Ziel-Notiz, l: Titel, so wie er nach dem Pfeil im Text steht }]
  if (!Array.isArray(a)) return [];
  const out = [];
  for (const x of a) {
    const e = typeof x === "string" ? { i: x, l: "" } : x;
    if (!e || typeof e.i !== "string" || !/^[A-Za-z0-9_-]{4,64}$/.test(e.i) || e.i === self || out.some(o => o.i === e.i)) continue;
    out.push({ i: e.i, l: typeof e.l === "string" ? e.l.replace(/[\n\r→]/g, " ").slice(0, 80) : "" });
  }
  return out.slice(0, LINK_MAX);
}
const LINK_ARROW = "→ ";
/* Beim Speichern: Verweise, deren Pfeil-Text gelöscht wurde, fallen weg. Hat die Ziel-Notiz einen neuen Titel, wird der Text angepasst. */
function syncLinks(text, links, self) {
  let t = text; const out = [];
  for (const e of cleanLinks(links, self)) {
    if (!e.l || !t.includes(LINK_ARROW + e.l)) continue;
    const tgt = notes.find(x => x.id === e.i);
    const cur = tgt ? noteLabel(tgt) : e.l;
    if (cur !== e.l) t = t.split(LINK_ARROW + e.l).join(LINK_ARROW + cur);
    out.push({ i: e.i, l: cur });
  }
  return { text: t, links: out };
}
function insertLinkText(ta, label) {
  const s0 = ta.selectionStart, e0 = ta.selectionEnd, before = ta.value.slice(0, s0);
  const ins = (before && !/\s$/.test(before) ? " " : "") + LINK_ARROW + label + " ";
  try { ta.setRangeText(ins, s0, e0, "end"); } catch (e) { ta.value = before + ins + ta.value.slice(e0); }
  ta.dispatchEvent(new Event("input", { bubbles: true }));
  try { ta.focus({ preventScroll: true }); } catch (e) {}
}
/* Lesen: aus "→ Titel" im Text wird ein grüner Verweis an genau dieser Stelle. Nur Textknoten werden ersetzt, nie HTML. */
function inlineLinks(el, n) {
  const ls = cleanLinks(n.links, n.id).filter(e => e.l).sort((a, b) => b.l.length - a.l.length);
  if (!el || !ls.length) return el;
  for (const e of ls) {
    const pat = LINK_ARROW + e.l, tgt = notes.find(x => x.id === e.i);
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), list = [];
    while (walk.nextNode()) { const t = walk.currentNode; if (t.nodeValue.includes(pat) && !(t.parentNode && t.parentNode.closest && t.parentNode.closest(".xlink"))) list.push(t); }
    for (const t of list) {
      const parts = t.nodeValue.split(pat), frag = document.createDocumentFragment();
      parts.forEach((part, k) => {
        if (part) frag.append(part);
        if (k < parts.length - 1) frag.append(h("button", { class: "xlink inl" + (tgt ? "" : " gone"), type: "button", title: tgt ? "" : tr("Notiz nicht mehr da"),
          onclick: ev => { ev.stopPropagation(); if (tgt) openLinked(e.i); else toast("Diese Notiz gibt es nicht mehr."); } }, svgIcon("link"), h("span", null, tgt ? noteLabel(tgt) : e.l)));
      });
      t.replaceWith(frag);
    }
  }
  return el;
}
/* PDF-Anhänge: jede PDF ist eine Gruppe von Bildkennungen (ihre Seiten), alle aus note.img, keine doppelt. */
function cleanPdf(a, ids) {
  if (!Array.isArray(a)) return [];
  const have = new Set(ids), used = new Set(), out = [];
  for (const g of a) {
    if (!Array.isArray(g) || out.length >= 20) continue;
    const pg = [];
    for (const x of g) if (typeof x === "string" && have.has(x) && !used.has(x) && pg.length < 20) { used.add(x); pg.push(x); }
    if (pg.length) out.push(pg);
  }
  return out;
}
function withPdf(n, o) { const p = cleanPdf(n.pdf, o.img || []); if (p.length) o.pdf = p; return o; }
const NOTES_MAX = 20000;   // höchstens so viele Notizen aus einer Sicherung (und zusammen beim Hinzufügen); der Tresor selbst wird nie deshalb abgelehnt
function cleanNotes(a) {
  if (!Array.isArray(a)) throw new Error("Ungültige Daten");
  // Jede Kennung nur einmal, sonst träfen Öffnen, Erledigen oder Löschen womöglich die falsche Notiz; jedes Bild nur bei
  // einer Notiz, sonst nähme das Löschen der einen die Bilder der anderen mit. Eine doppelte Notiz (nur aus einer
  // präparierten Sicherung möglich) bekommt eine neue Kennung, ihr Inhalt bleibt; schon vergebene Bilder fallen bei ihr weg.
  const ids = new Set(), imgs = new Set();
  return a.filter(n => n && typeof n.id === "string" && typeof n.text === "string" && Number.isFinite(n.created) && Number.isFinite(n.expires))
    .map(n => {
      let id = n.id;
      if (!id || ids.has(id)) { do { id = uid(); } while (ids.has(id)); }
      ids.add(id);
      const img = cleanImgIds(n.img).filter(x => !imgs.has(x)); img.forEach(x => imgs.add(x));
      return withPdf(n, Object.assign({ id, text: n.text, created: n.created, expires: n.expires, auto: n.auto === true, color: cleanColor(n.color), pinned: n.pinned === true }, (Number.isFinite(n.edited) && n.edited > 0 ? { edited: n.edited } : {}), (n.done === true ? { done: true } : {}), (n.locked === true ? { locked: true } : {}), (Number.isFinite(n.sink) && n.sink > 0 ? { sink: n.sink } : {}), (Number.isFinite(n.remind) && n.remind > 0) ? (n.remindDone === true ? { remind: n.remind, remindDone: true } : { remind: n.remind }) : {}, (cleanRepeat(n.repeat) && Number.isFinite(n.remind) && n.remind > 0 && Number.isFinite(n.rbase) ? { repeat: n.repeat, rbase: n.rbase } : {}), cleanDraw(n.draw) ? { draw: cleanDraw(n.draw) } : {}, img.length ? { img } : {}, cleanCk(n.ck) ? { ck: cleanCk(n.ck) } : {}, (cleanBurn(n.burn) ? (Number.isFinite(n.burnOpened) && n.burnOpened > 0 ? { burn: n.burn, burnOpened: n.burnOpened } : { burn: n.burn }) : {}),
      cleanHist(n.hist).length && !cleanBurn(n.burn) ? { hist: cleanHist(n.hist) } : {}, cleanLinks(n.links, id).length ? { links: cleanLinks(n.links, id) } : {}));
    });
}
// </crypto>

/* Passwortstärke: grobe Schätzung, nur zur Orientierung. Hart verlangt wird nur die Mindestlänge. */
const PW_MIN = 12;
const PW_COMMON = ["passwort", "password", "qwert", "qwertz", "asdf", "abcdef", "123456", "12345678", "letmein", "chiffre", "iloveyou", "welcome", "hallo123"];
function pwScore(pw) {
  // Eine von Chiffre vorgeschlagene Passphrase ist zufällig gezogen: rund 55 Bit, egal wie kurz die Wörter sind oder ob ein
  // Wort zufällig wie ein häufiges Muster aussieht. Die Faustregel unten würde sonst manche Vorschläge „Mittel“ nennen (1.45.97).
  try { for (const g of Object.values(GENS)) if (g.cur && g.cur === pw) return { level: 3, bits: 55, common: false }; } catch (e) {}
  const chars = Array.from(pw), len = chars.length;
  if (len < PW_MIN) return { level: 0, bits: 0 };
  const low = pw.toLowerCase();
  const distinct = new Set(chars).size;
  const eff = distinct >= len * 0.4 ? len : distinct + (len - distinct) * 0.3;
  const wordy = /^[\p{L}\s-]+$/u.test(pw) && (pw === low || !/[A-Z]{2,}/.test(pw));
  let bits;
  if (wordy) bits = 2.5 * eff;
  else {
    let pool = 0;
    if (/[a-zß-ÿ]/.test(pw)) pool += 26;
    if (/[A-ZÀ-Þ]/.test(pw)) pool += 26;
    if (/\d/.test(pw)) pool += 10;
    if (/[^\p{L}\d]/u.test(pw)) pool += 33;
    bits = eff * Math.log2(Math.max(pool, 10)) * 0.75;
  }
  const common = PW_COMMON.some(w => low.includes(w));
  let level = bits < 36 ? 1 : bits < 64 ? 2 : 3;
  if (common) level = Math.min(level, 1);
  return { level, bits, common };
}
function pwScoreText(pw) {
  if (!pw) return "";
  const s = pwScore(pw);
  if (s.level === 0) return tr("Zu kurz. Mindestens {n} Zeichen.", { n: PW_MIN });
  if (s.common) return tr("Schwach: enthält ein sehr häufiges Muster.");
  return [, tr("Schwach. Länger und mit mehr Wörtern wird es besser."), tr("Mittel. Mehr Länge macht es deutlich sicherer."), tr("Stark.")][s.level];
}
function bindMeter(input, meter, text) {
  const upd = () => { const v = input.value; meter.dataset.l = v ? String(pwScore(v).level) : ""; text.textContent = pwScoreText(v); };
  input.addEventListener("input", upd);
  upd();
  return upd;
}

const STORE_KEY = "chiffre.vault";
const DAY = 86400000;
const WARN_CHOICES = [1, 6, 12, 24]; // Stunden
function warnMs() {
  let h = 6;
  try { const v = Number(localStorage.getItem("chiffre.warnHours")); if (WARN_CHOICES.includes(v)) h = v; } catch (e) {}
  return h * 3600000; // so lange vor dem automatischen Löschen kommt die Vorwarnung
}
const MAX_BACKUP = 48 * 1024 * 1024;
let memVault = null, storageOk = true;
// Speicherfehler (seit 1.45.93): memOnly = schon beim Start kein Speicher (Browser), dann bleibt alles im Arbeitsspeicher wie bisher.
// Sonst ist ein gescheitertes Ablegen ein Fehler: storeErr sagt welcher ("full" = Tresorspeicher voll), persistPending zählt
// laufende Speichervorgänge. Solange etwas läuft oder gescheitert ist, räumt Chiffre weder Bilder noch Entwürfe weg.
let memOnly = false, storeErr = "", persistPending = 0;
const STORE_FULL_MSG = "Speichern fehlgeschlagen: Der Tresor ist voll. Lösche nicht mehr benötigte Notizen. Deine letzten Änderungen sind noch nicht gespeichert.";
const STORE_FAIL_MSG = "Speichern fehlgeschlagen. Deine letzten Änderungen sind noch nicht gespeichert. Bitte versuche es erneut.";
let key = null, meta = null, notes = [];
let openId = null, readId = null, armedId = null, armTimer = null, tickTimer = null, hiddenAt = 0;
let lockGen = 0;   // zählt jede Sperre, auch eine, die kommt, während noch entsperrt wird: ein laufendes Entsperren sieht daran, dass es nicht mehr öffnen darf
/* Auto-Sperre: Sekunden im Hintergrund, bevor Chiffre sich sperrt */
const LOCK_CHOICES = [0, 60, 300];
let pickerUntil = 0;
function lockDelay() {
  try { const raw = localStorage.getItem("chiffre.lockAfter"); if (raw !== null && LOCK_CHOICES.includes(Number(raw))) return Number(raw); } catch (e) {}
  return 60;
}
function nativeLock() { const n = window.ChiffreNative; return !!n && typeof n.setLockDelay === "function"; }
function pushLockDelay() { if (nativeLock()) { try { window.ChiffreNative.setLockDelay(lockDelay()); } catch (e) {} } }
let chosen = { label: "1 Woche", days: 7 };
const NEVER = 8640000000000000;   // "ohne Ablauf": größtes gültiges Datum, bleibt eine normale Zahl (Sicherungen bleiben kompatibel)
const isNever = n => n.expires >= NEVER;
// Erinnerung an eine einzelne Notiz: n.remind = Zeitpunkt (ms), n.remindDone = erledigt
const hasRemind = n => Number.isFinite(n.remind) && n.remind > 0;
const isDue = (n, now) => hasRemind(n) && n.remind <= now && !n.remindDone && !n.done;
function toLocalInput(ts) {
  const d = new Date(ts), p = x => String(x).padStart(2, "0");
  return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + "T" + p(d.getHours()) + ":" + p(d.getMinutes());
}
// Schnellwahl für Erinnerungen: heute Abend, morgen früh usw. Die genaue Zeit bleibt im Feld darüber wählbar.
function remindPresets(now) {
  const d = new Date(now), at = (days, hh) => { const x = new Date(d.getFullYear(), d.getMonth(), d.getDate() + days, hh, 0, 0, 0); return x.getTime(); };
  const out = [["In 1 Stunde", Math.ceil((now + 3600000) / 60000) * 60000]];
  if (at(0, 19) - now > 30 * 60000) out.push(["Heute Abend", at(0, 19)]);
  out.push(["Morgen früh", at(1, 8)]);
  const toMon = ((8 - d.getDay()) % 7) || 7;
  out.push(["Nächste Woche", at(toMon, 9)]);
  return out;
}
function buildRemindChips(box, input, after, field) {
  if (!box) return;
  const cur = fromLocalInput(input.value);
  const presets = remindPresets(Date.now()).map(([label, ts]) => [label, toLocalInput(ts)]);
  // Das Feld für Datum und Uhrzeit erscheint nur bei "Eigene Zeit" oder wenn schon eine eigene Zeit gesetzt ist
  if (box._custom === undefined) box._custom = !!cur && !presets.some(([, v]) => v === toLocalInput(cur));
  const fire = () => {
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    buildRemindChips(box, input, after, field);
    if (after) after();
  };
  // Gewählter Knopf bleibt markiert, auch wenn „In 1 Stunde“ eine Minute später einen anderen Wert hätte (bis 1.47.0 ging die
  // Markierung beim nächsten Neuaufbau verloren). Gilt nur, solange das Feld noch genau den gewählten Wert hat.
  const picked = box._preset && box._preset.v === input.value ? box._preset.label : null;
  const chips = presets.map(([label, val]) => {
    const on = !!cur && (picked ? picked === label : toLocalInput(cur) === val);
    return h("button", { class: "chip", type: "button", "aria-pressed": String(on), onclick: () => {
      box._custom = false;
      input.value = on ? "" : val;   // erneuter Tipp nimmt die Erinnerung wieder weg
      box._preset = on ? null : { label, v: val };
      fire();
    } }, tr(label));
  });
  chips.push(h("button", { class: "chip", type: "button", "aria-pressed": String(box._custom === true), onclick: () => {
    box._custom = !box._custom; box._preset = null;
    if (!box._custom) input.value = "";
    fire();
    if (box._custom) { try { input.focus(); } catch (e) {} }
  } }, tr("Eigene Zeit")));
  box.replaceChildren(...chips);
  box.setAttribute("aria-label", tr("Erinnerung schnell wählen"));
  if (field) field.hidden = !box._custom;
}
function resetRemindUI() {
  const box = $("remindChips");
  if (box) box._custom = undefined;
  $("remindNew").value = ""; newRepeat = "";
}
function fromLocalInput(v) {
  if (!v) return 0;
  const t = new Date(v).getTime();
  return Number.isFinite(t) ? t : 0;
}
function remindText(ts) {
  return new Date(ts).toLocaleString(locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}
/* Zeit beim Schreiben erkennen ("Zahnarzt anrufen morgen 10 Uhr", "call mom friday at 6pm"): nur auf dem Gerät, mit festen Regeln für Deutsch und Englisch.
   Liefert Zeitpunkt und Stelle im Text oder null. Ein Tag ohne Uhrzeit gilt um 9 Uhr, eine Uhrzeit ohne Tag heute (schon vorbei: morgen). */
const WHEN_WD = { sonntag: 0, montag: 1, dienstag: 2, mittwoch: 3, donnerstag: 4, freitag: 5, samstag: 6, sunday: 0, monday: 1, tuesday: 2, wednesday: 3, thursday: 4, friday: 5, saturday: 6 };
const WHEN_MON = { januar: 0, jan: 0, january: 0, februar: 1, feb: 1, february: 1, märz: 2, maerz: 2, mär: 2, march: 2, mar: 2, april: 3, apr: 3, mai: 4, may: 4, juni: 5, jun: 5, june: 5, juli: 6, jul: 6, july: 6,
  august: 7, aug: 7, september: 8, sept: 8, sep: 8, oktober: 9, okt: 9, october: 9, oct: 9, november: 10, nov: 10, dezember: 11, dez: 11, december: 11, dec: 11 };
const WHEN_PART = { früh: 8, frueh: 8, morgens: 8, vormittags: 10, vormittag: 10, mittags: 12, mittag: 12, nachmittags: 15, nachmittag: 15, abends: 19, abend: 19, nachts: 22,
  morning: 8, noon: 12, afternoon: 15, evening: 19, night: 22, tonight: 19 };
const WHEN_NUM = { ein: 1, eine: 1, einer: 1, einem: 1, einen: 1, a: 1, an: 1, one: 1, zwei: 2, two: 2, drei: 3, three: 3, vier: 4, four: 4, fünf: 5, five: 5, zehn: 10, ten: 10, zwanzig: 20, twenty: 20, dreißig: 30, thirty: 30, halben: 0.5, half: 0.5 };
function parseWhen(text, now, caret) {
  if (!text) return null;
  const low = text.toLowerCase(), base = new Date(now);
  const day0 = add => new Date(base.getFullYear(), base.getMonth(), base.getDate() + add);
  const L = "(?<![\\p{L}\\d])", R = "(?![\\p{L}\\d])";   // Wortgrenzen, die auch Umlaute kennen
  const days = [], times = [], whole = [];
  const scan = (re, fn) => { const rx = new RegExp(re, "giu"); let m; while ((m = rx.exec(low))) { const r = fn(m); if (r) { r.s = m.index; r.e = m.index + m[0].length; } if (rx.lastIndex === m.index) rx.lastIndex++; } };
  // Tag und Tageszeit in einem: "heute Abend", "morgen früh", "tomorrow morning", "tonight"
  scan(L + "(heute|morgen|übermorgen|uebermorgen|today|tomorrow)\\s+(früh|frueh|morgen|vormittag|mittag|nachmittag|abend|nacht|morning|afternoon|evening|night)" + R, m => {
    const add = /^(heute|today)$/.test(m[1]) ? 0 : /^(morgen|tomorrow)$/.test(m[1]) ? 1 : 2;
    const part = m[2] === "morgen" ? 8 : m[2] === "nacht" ? 22 : WHEN_PART[m[2]] || WHEN_PART[m[2] + "s"];
    const r = { d: day0(add), h: part, mi: 0 }; days.push(r); return r; });
  scan(L + "tonight" + R, () => { const r = { d: day0(0), h: WHEN_PART.tonight, mi: 0 }; days.push(r); return r; });
  scan(L + "(heute|today)" + R, () => { const r = { d: day0(0) }; days.push(r); return r; });
  scan(L + "(übermorgen|uebermorgen|day after tomorrow)" + R, () => { const r = { d: day0(2) }; days.push(r); return r; });
  scan(L + "(morgen|tomorrow)" + R, m => {   // "am Morgen", "heute Morgen" meinen die Tageszeit, nicht den nächsten Tag
    const before = low.slice(Math.max(0, m.index - 6), m.index);
    if (/(am|heute|jeden|guten)\s+$/.test(before)) return null;
    const r = { d: day0(1) }; days.push(r); return r; });
  scan(L + "(?:(?:am|nächsten|naechsten|nächste|kommenden|next|on|this)\\s+)?(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|monday|tuesday|wednesday|thursday|friday|saturday|sunday)" + R, m => {
    const wd = WHEN_WD[m[1]]; let add = (wd - base.getDay() + 7) % 7; if (add === 0) add = 7;
    const r = { d: day0(add) }; days.push(r); return r; });
  const mkDate = (dd, mm, yy) => {
    if (!(dd >= 1 && dd <= 31 && mm >= 0 && mm <= 11)) return null;
    let y = yy ? (yy < 100 ? 2000 + yy : yy) : base.getFullYear();
    let d = new Date(y, mm, dd); if (d.getMonth() !== mm) return null;
    if (!yy && d < day0(0)) d = new Date(y + 1, mm, dd);
    return d;
  };
  scan(L + "(?:am\\s+|on\\s+)?(\\d{1,2})\\.(\\d{1,2})\\.(\\d{4}|\\d{2})?(?![\\d.:])", m => { const d = mkDate(+m[1], +m[2] - 1, m[3] ? +m[3] : 0); if (!d) return null; const r = { d }; days.push(r); return r; });
  const MON = Object.keys(WHEN_MON).sort((a, b) => b.length - a.length).join("|");
  scan(L + "(?:am\\s+|on\\s+|the\\s+)?(\\d{1,2})(?:\\.|st|nd|rd|th)?\\s*(?:of\\s+)?(" + MON + ")\\.?(?:\\s+(\\d{4}))?" + R, m => { const d = mkDate(+m[1], WHEN_MON[m[2]], m[3] ? +m[3] : 0); if (!d) return null; const r = { d }; days.push(r); return r; });
  scan(L + "(?:on\\s+)?(" + MON + ")\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?(?:,?\\s+(\\d{4}))?" + R, m => { const d = mkDate(+m[2], WHEN_MON[m[1]], m[3] ? +m[3] : 0); if (!d) return null; const r = { d }; days.push(r); return r; });
  // Uhrzeit: "10 Uhr", "10:30", "um 10.30", "um 7", "6pm", "at 6:30 pm"
  const hm = (h, mi, ap) => {
    if (ap) { ap = ap.replace(/\./g, ""); if (h > 12 || h < 1) return null; if (ap === "pm" && h < 12) h += 12; if (ap === "am" && h === 12) h = 0; }
    return h >= 0 && h <= 23 && mi >= 0 && mi <= 59 ? { h, mi } : null;
  };
  scan(L + "(?:(um|at|gegen|ab|by)\\s+)?(\\d{1,2})(?::|\\.)(\\d{2})\\s*(uhr|h|am|pm|a\\.m\\.|p\\.m\\.)?" + R, m => {
    if (m[3].length !== 2) return null;
    if (low[m.index + m[0].length] === "." && /\d/.test(low[m.index + m[0].length + 1] || "")) return null;   // 10.11.2026 ist ein Datum
    if (m[0].includes(".") && !m[1] && !m[4]) return null;   // "10.30" allein kann ein Preis sein
    const t = hm(+m[2], +m[3], m[4] && /[ap]/.test(m[4]) ? m[4] : ""); if (!t) return null; times.push(t); return t; });
  scan(L + "(?:(um|at|gegen|ab|by)\\s+)?(\\d{1,2})\\s*(uhr|h|am|pm|a\\.m\\.|p\\.m\\.)" + R, m => { const t = hm(+m[2], 0, /[ap]/.test(m[3]) ? m[3] : ""); if (!t) return null; times.push(t); return t; });
  scan(L + "(um|at)\\s+(\\d{1,2})(?![\\d:.]|\\s*(?:uhr|h|am|pm|a\\.m|p\\.m|%|€|euro|minuten|min|stunden|tage|leute|personen|people))" + R, m => { const t = hm(+m[2], 0, ""); if (!t) return null; times.push(t); return t; });
  scan(L + "(früh|frueh|morgens|vormittags|mittags|nachmittags|abends|nachts|in the morning|in the afternoon|in the evening|at noon|at night)" + R, m => {
    const k = m[1].replace(/^(in the|at) /, ""); const t = { h: WHEN_PART[k], mi: 0, part: true }; times.push(t); return t; });
  // Abstand von jetzt: "in 2 Stunden", "in einer Woche", "in 30 min"
  scan(L + "in\\s+(\\d{1,3}|ein|eine|einer|einem|einen|a|an|one|zwei|two|drei|three|vier|four|fünf|five|zehn|ten|zwanzig|twenty|dreißig|thirty|einer halben|a half|half an)\\s*(minuten|minute|min|stunden|stunde|std|tagen|tag|wochen|woche|minutes|minute|mins|hours|hour|hrs|days|day|weeks|week)" + R, m => {
    const n = /^\d/.test(m[1]) ? +m[1] : (/halb|half/.test(m[1]) ? 0.5 : WHEN_NUM[m[1]] || 1);
    const u = m[2], ms = /^(min|minute)/.test(u) ? 60000 : /^(stund|std|hour|hr)/.test(u) ? 3600000 : /^(tag|day)/.test(u) ? DAY : 7 * DAY;
    if (!(n > 0) || n * ms > 366 * DAY) return null;
    const r = { ts: Math.round((now + n * ms) / 60000) * 60000 }; whole.push(r); return r; });
  // Zusammensetzen: Tag und Uhrzeit, die dicht beieinander stehen ("morgen um 10", "10 Uhr am Freitag")
  const gapOk = (a, b) => { const lo = Math.min(a.e, b.e), hi = Math.max(a.s, b.s); if (hi < lo) return false; return /^[\s,]*(?:um|at|gegen|ab|,|-|–)?[\s,]*$/.test(low.slice(lo, hi)) && hi - lo <= 8; };
  const cands = whole.map(w => ({ ts: w.ts, s: w.s, e: w.e }));
  const usedT = new Set();
  for (const d of days) {
    const t = times.find(t => !usedT.has(t) && gapOk(d, t));
    if (t) usedT.add(t);
    const h = t ? t.h : d.h !== undefined ? d.h : 9, mi = t ? t.mi : d.mi || 0;
    const x = new Date(d.d.getFullYear(), d.d.getMonth(), d.d.getDate(), h, mi).getTime();
    cands.push({ ts: x, s: t ? Math.min(d.s, t.s) : d.s, e: t ? Math.max(d.e, t.e) : d.e });
  }
  for (const t of times) {
    if (usedT.has(t) || days.some(d => d.s <= t.s && d.e >= t.e)) continue;
    let x = new Date(base.getFullYear(), base.getMonth(), base.getDate(), t.h, t.mi).getTime();
    if (x <= now) x += DAY;
    cands.push({ ts: x, s: t.s, e: t.e });
  }
  // Teilstücke, die in einem größeren Treffer stecken, fallen weg; gewählt wird der Treffer am nächsten vor dem Cursor
  const list = cands.filter(c => c.ts > now + 60000 && !cands.some(o => o !== c && o.s <= c.s && o.e >= c.e && (o.e - o.s) > (c.e - c.s)));
  if (!list.length) return null;
  const cur = caret === undefined || caret === null ? text.length : caret;
  list.sort((a, b) => { const da = a.e <= cur ? cur - a.e : 1e6 + a.s - cur, db = b.e <= cur ? cur - b.e : 1e6 + b.s - cur; return da - db; });
  const best = list[0];
  return { ts: best.ts, s: best.s, e: best.e, text: text.slice(best.s, best.e) };
}
function whenLabel(ts, now) {   // "heute, 18:00", "morgen, 10:00", sonst Datum mit Uhrzeit
  const d = new Date(ts), b = new Date(now || Date.now());
  const dd = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(b.getFullYear(), b.getMonth(), b.getDate())) / DAY);
  const hhmm = d.toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" });
  if (dd === 0) return tr("heute, {t}", { t: hhmm });
  if (dd === 1) return tr("morgen, {t}", { t: hhmm });
  if (dd > 1 && dd < 7) return d.toLocaleDateString(locale(), { weekday: "long" }) + ", " + hhmm;
  return remindText(ts);
}
// Vorschlag über der unteren Leiste: "Erinnern: morgen, 10:00". Ein Tipp setzt die Erinnerung, das Kreuz blendet ihn für diese Stelle aus.
/* Etiketten-Vorschläge: das Wort mit # direkt vor dem Cursor und passende vorhandene Etiketten (häufigste zuerst, Schreibweise wie zuerst benutzt) */
function tagToken(ta) {
  const pos = ta.selectionEnd; if (pos !== ta.selectionStart) return null;
  const m = /(^|[\s(])#([\p{L}\p{N}_-]{1,30})$/u.exec(ta.value.slice(0, pos));
  return m ? { word: m[2], start: pos - m[2].length - 1, end: pos } : null;
}
function tagSuggestions(word) {
  const w = word.toLowerCase(), count = new Map(), shown = new Map();
  for (const n of notes) {
    const seen = new Set();
    for (const m of n.text.matchAll(TAG_RE)) {
      const k = m[2].toLowerCase(); if (seen.has(k)) continue; seen.add(k);
      count.set(k, (count.get(k) || 0) + 1); if (!shown.has(k)) shown.set(k, m[2]);
    }
  }
  return [...count.keys()].filter(k => k.startsWith(w) && k !== w).sort((a, b) => count.get(b) - count.get(a) || a.localeCompare(b)).slice(0, 4).map(k => shown.get(k));
}
function timeHint(ta, getRemind, setRemind) {
  const keep = e => e.preventDefault();   // die Tastatur bleibt offen
  const label = h("span", { class: "th-l" });
  const go = h("button", { class: "th-go", type: "button", onpointerdown: keep, onmousedown: keep }, bellIcon(), label);
  const x = h("button", { class: "th-x", type: "button", "aria-label": tr("Vorschlag ausblenden"), onpointerdown: keep, onmousedown: keep }, "×");
  const tagsBox = h("span", { class: "th-tags" });
  const wrap = h("div", { class: "time-hint", role: "status" }, go, x, tagsBox);
  let cur = null, timer = 0;
  const skip = new Set();
  const upd = () => {
    timer = 0;
    // Etiketten zuerst: wer gerade "#Ein" tippt, bekommt passende vorhandene Etiketten zum Antippen
    const focused = document.activeElement === ta || wrap.contains(document.activeElement);
    const tg = focused ? tagToken(ta) : null;
    const sugg = tg ? tagSuggestions(tg.word) : [];
    wrap.classList.toggle("tags", sugg.length > 0);
    tagsBox.replaceChildren(...sugg.map(t => h("button", { class: "th-tag", type: "button", onpointerdown: keep, onmousedown: keep,
      onclick: () => { const g = tagToken(ta); if (!g) return; try { ta.setRangeText("#" + t + " ", g.start, g.end, "end"); } catch (e) {} ta.dispatchEvent(new Event("input", { bubbles: true })); haptic("tick"); } }, "#" + t)));
    if (sugg.length) { cur = null; wrap.classList.add("on"); return; }
    const r = focused ? parseWhen(ta.value, Date.now(), ta.selectionEnd) : null;
    const show = !!r && !skip.has(r.text.trim() + "|" + r.ts) && Math.abs((getRemind() || 0) - r.ts) >= 60000;
    cur = show ? r : null;
    if (show) { label.textContent = tr("Erinnern: {when}", { when: whenLabel(r.ts) }); go.setAttribute("aria-label", tr("Erinnerung setzen: {when}", { when: whenLabel(r.ts) })); }
    wrap.classList.toggle("on", show);
  };
  const soon = () => { clearTimeout(timer); timer = setTimeout(upd, 250); };
  ta.addEventListener("input", soon); ta.addEventListener("blur", () => setTimeout(upd, 0));   // nur beim Tippen, nicht schon beim Öffnen einer bestehenden Notiz
  go.addEventListener("click", () => { if (!cur) return; const r = cur; setRemind(r.ts); haptic("confirm"); skip.add(r.text.trim() + "|" + r.ts); upd(); });
  x.addEventListener("click", () => { if (cur) skip.add(cur.text.trim() + "|" + cur.ts); upd(); });
  wrap._upd = upd;
  return wrap;
}
// Eine Notiz mit offener Erinnerung darf nicht vorher ablaufen: Ablauf mindestens einen Tag danach.
function guardExpiry(n) {
  if (hasRemind(n) && !n.remindDone && !isNever(n) && n.expires < n.remind + DAY) { n.expires = n.remind + DAY; return true; }
  return false;
}
// Wiederholte Erinnerung (in beiden Modi): n.repeat = "day" | "week" | "month" | "year", mit eigenem Abstand "day:2" (alle 2 Tage) usw.
// n.rbase = Ausgangszeitpunkt der Serie, n.remind = der nächste Termin
const REPEAT_AHEAD = { day: 14, week: 8, month: 6, year: 2 };   // so viele Termine gibt die App im Voraus an Android, falls sie länger nicht geöffnet wird
const REPEAT_MAX = { day: 31, week: 12, month: 12, year: 10 };   // darüber nimmt man die nächste Einheit
function parseRepeat(r) {   // { u: Einheit, k: Abstand } oder null
  const m = /^(day|week|month|year)(?::(\d{1,2}))?$/.exec(typeof r === "string" ? r : "");
  if (!m) return null;
  const k = m[2] ? Number(m[2]) : 1;
  return k >= 1 && k <= REPEAT_MAX[m[1]] ? { u: m[1], k } : null;
}
const cleanRepeat = r => { const p = parseRepeat(r); return !p ? "" : p.k === 1 ? p.u : p.u + ":" + p.k; };
const repeatAhead = r => { const p = parseRepeat(r); return p ? Math.max(2, Math.ceil(REPEAT_AHEAD[p.u] / Math.min(p.k, 4))) : 0; };
function repeatNext(base, rule, after) {   // erster Termin der Serie nach "after", immer vom Ausgangszeitpunkt aus gerechnet (der 31. wird im Februar der 28., danach wieder der 31.)
  const p = parseRepeat(rule) || { u: "month", k: 1 };
  const b = new Date(base), y = b.getFullYear(), mo = b.getMonth(), d = b.getDate(), hh = b.getHours(), mi = b.getMinutes();
  for (let i = 1; i < 20000; i++) {
    const k = i * p.k;
    let t;
    if (p.u === "day") t = new Date(y, mo, d + k, hh, mi);
    else if (p.u === "week") t = new Date(y, mo, d + 7 * k, hh, mi);
    else if (p.u === "year") t = new Date(y + k, mo, Math.min(d, new Date(y + k, mo + 1, 0).getDate()), hh, mi);   // der 29. Februar wird sonst der 28.
    else t = new Date(y, mo + k, Math.min(d, new Date(y, mo + k + 1, 0).getDate()), hh, mi);
    if (t.getTime() > after) return t.getTime();
  }
  return after + DAY;
}
function repeatLabel(r) {
  const p = parseRepeat(r); if (!p) return "";
  if (p.k === 1) return tr(p.u === "day" ? "täglich" : p.u === "week" ? "wöchentlich" : p.u === "year" ? "jährlich" : "monatlich");
  return tr(p.u === "day" ? "alle {n} Tage" : p.u === "week" ? "alle {n} Wochen" : p.u === "year" ? "alle {n} Jahre" : "alle {n} Monate", { n: p.k });
}
function advanceRepeat(n, now) { n.remind = repeatNext(Number.isFinite(n.rbase) ? n.rbase : n.remind, n.repeat, now); delete n.remindDone; guardExpiry(n); }
const SOON_MS = 24 * 3600000;   // "läuft bald ab": die nächsten 24 Stunden
const isSoon = (n, now) => !n.done && !isNever(n) && n.expires > now && n.expires - now <= SOON_MS;

const $ = id => document.getElementById(id);

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    el.append(typeof kid === "object" ? kid : document.createTextNode(kid));
  }
  return el;
}

/* Speicher */
function loadVault() {
  try { const s = localStorage.getItem(STORE_KEY); return s ? JSON.parse(s) : memVault; } catch (e) { return memVault; }
}
let lastExp = null;   // zuletzt an Android gemeldete Liste: unverändert heißt kein Aufruf (die Brücke blockiert die Oberfläche, bis Android fertig ist)
// true = abgelegt. Scheitert das Ablegen, bleibt memVault beim zuletzt wirklich abgelegten Stand (seit 1.45.93; vorher galt der
// neue Stand intern als gespeichert). Nur ohne jeden Speicher seit dem Start (memOnly) lebt der Tresor im Arbeitsspeicher.
function isQuotaErr(e) { return !!e && (e.name === "QuotaExceededError" || e.name === "NS_ERROR_DOM_QUOTA_REACHED" || e.code === 22 || e.code === 1014); }
function saveVault(v) {
  try { localStorage.setItem(STORE_KEY, JSON.stringify(v)); memVault = v; storageOk = true; storeErr = ""; return true; }
  catch (e) {
    storageOk = false;
    if (memOnly) { memVault = v; return true; }
    storeErr = isQuotaErr(e) ? "full" : "other";
    return false;
  }
}
function storeError() { const e = new Error(tr(storeErr === "full" ? STORE_FULL_MSG : STORE_FAIL_MSG)); e.code = "store"; return e; }
function showStoreState() {   // oben in der App: ohne Speicher (Browser) der alte Hinweis, nach einem gescheiterten Ablegen der neue
  const a = $("noStore"), b = $("storeFail");
  if (a) a.hidden = storageOk || !memOnly;
  if (b) { const fail = !storageOk && !memOnly; b.hidden = !fail; b.textContent = fail ? tr(storeErr === "full" ? STORE_FULL_MSG : STORE_FAIL_MSG) : ""; }
}
/* Rückweg bei gescheitertem Speichern (seit 1.45.93): Kopie einer Notiz und zurück auf genau diesen Stand */
function noteCopy(n) { try { return structuredClone(n); } catch (e) { return JSON.parse(JSON.stringify(n)); } }
function noteBack(n, c) { if (!n || !c) return; for (const k of Object.keys(n)) if (!(k in c)) delete n[k]; Object.assign(n, c); }
/* Ohne Passwort (nur in der Android-App, siehe NoLock.java): Der Tresor ist mit einem Zufallspasswort verschlüsselt, das
   im Android-Keystore liegt. Die App öffnet ohne Abfrage. Sicherungen bekommen ein eigenes Sicherungspasswort. */
function nlNative() { const n = window.ChiffreNative; return n && typeof n.noLockGet === "function" && typeof n.noLockSet === "function" ? n : null; }
function noLock() { try { return !!nlNative() && localStorage.getItem("chiffre.nolock") === "1"; } catch (e) { return false; } }
function nlSecret() { return "nl-" + b64(crypto.getRandomValues(new Uint8Array(32))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
function nlBackupPw() { const n = nlNative(); try { return n ? String(n.noLockGet("backup") || "") : ""; } catch (e) { return ""; } }
/* Ein offener Entwurf (seit 1.45.80): angefangener Text im Schreiben-Bildschirm bleibt über Sperren und App-Ende erhalten.
   Er liegt nur verschlüsselt vor (AES-GCM mit dem Tresorschlüssel, eigene Bindung, aufgefüllt wie der Tresor) und gehört
   nicht in die Sicherung. Text, Titel, Farbe, Ablauf, Erinnerung und Anheften; Bilder, Zeichnungen und Verweise nicht. */
const DRAFT_KEY = "chiffre.draft";
const draftAad = () => enc.encode("chiffre-draft-v1");
let draftT = 0, draftGen = 0, draftRestoring = false, draftTail = Promise.resolve(), draftDoneGen = -1;
function draftState() {
  const text = $("composer").value, title = $("titleNew").value;
  if (!text.trim() && !title.trim()) return null;
  return { text, title, color: newColor || "", pin: !!$("pinNew").checked, auto: !!$("autoNew").checked, burn: newBurn || "",
    remind: $("remindNew").value || "", repeat: newRepeat || "", chosen: Object.assign({}, chosen), custom: $("customDate").value || "" };
}
function saveDraftNow() {
  clearTimeout(draftT);
  if (!key || draftRestoring || wipingNow) return draftTail;
  syncOpenEdit();
  const st = draftState(), k = key, gen = wipeGen, dg = draftGen;
  // Entwürfe beim Bearbeiten erst schreiben, wenn die gespeicherten nach dem Entsperren geladen sind (sonst überschriebe ein leerer Stand sie)
  const eds = editLoaded ? (Object.keys(editDrafts).length ? JSON.stringify(editDrafts) : "") : null, es = ++editSeq;
  const job = async () => {
    if (gen !== wipeGen) return;   // Tresor inzwischen gelöscht
    if (dg === draftGen) {   // sonst inzwischen gespeichert oder verworfen
      if (!st) lsDel(DRAFT_KEY);
      else {
        const iv = crypto.getRandomValues(new Uint8Array(12));
        const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: draftAad() }, k, padVaultPlaintext(enc.encode(JSON.stringify(st))));
        if (gen === wipeGen && dg === draftGen) lsSet(DRAFT_KEY, JSON.stringify({ v: 1, iv: b64(iv), ct: b64(new Uint8Array(ct)) }));
      }
    }
    if (eds === null || es !== editSeq || gen !== wipeGen) return;   // nicht geladen oder ein neuerer Stand folgt
    if (!eds) { lsDel(EDIT_DRAFT_KEY); return; }
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: editDraftAad() }, k, padVaultPlaintext(enc.encode(eds)));
    if (gen === wipeGen && es === editSeq) lsSet(EDIT_DRAFT_KEY, JSON.stringify({ v: 1, iv: b64(iv), ct: b64(new Uint8Array(ct)) }));
  };
  draftTail = draftTail.then(job, job).catch(() => {});
  return draftTail;
}
function saveDraftSoon() { if (draftRestoring) return; clearTimeout(draftT); draftT = setTimeout(saveDraftNow, 800); }
function dropDraft() { draftGen++; clearTimeout(draftT); lsDel(DRAFT_KEY); }   // gespeichert oder verworfen: kein Entwurf mehr
async function restoreDraft() {
  let raw = null; try { raw = localStorage.getItem(DRAFT_KEY); } catch (e) {}
  if (!raw || !key) return false;
  if (draftDoneGen === lockGen) return false;   // je Entsperren nur einmal: ein zweiter Aufruf (etwa nach dem Umstellen der Schlüsselableitung) würde den Text doppeln
  draftDoneGen = lockGen;
  const k = key, gen = lockGen;
  let d;
  try {
    const o = JSON.parse(raw);
    const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: ub64(o.iv), additionalData: draftAad() }, k, ub64(o.ct));
    d = JSON.parse(dec.decode(pt));
  } catch (e) { if (gen === lockGen && key === k) lsDel(DRAFT_KEY); return false; }   // passt nicht (mehr) zum Schlüssel: verwerfen
  if (gen !== lockGen || key !== k || !d || typeof d !== "object") return false;
  draftRestoring = true;
  try {
    const ta = $("composer"), cur = ta.value, dt = String(d.text || "");
    // schon etwas im Editor (etwa gerade geteilter Text): der Entwurf kommt davor, nichts geht verloren; steht er schon drin, bleibt alles, wie es ist
    if (!cur.includes(dt.trim())) ta.value = dt + (cur.trim() ? "\n\n" + cur : "");
    if (!$("titleNew").value.trim()) $("titleNew").value = String(d.title || "");
    if (typeof d.color === "string") setNewColor(d.color);
    $("pinNew").checked = !!d.pin; $("autoNew").checked = !!d.auto;
    if (cleanBurn(d.burn)) newBurn = cleanBurn(d.burn);
    const c = d.chosen || {};
    expiryRestored = true;
    if (c.never) chosen = { never: true };
    else if (c.custom && typeof d.custom === "string" && d.custom) { chosen = { custom: true }; $("customDate").value = d.custom; }
    else { const o = options.find(([l, days]) => days === c.days); if (o) chosen = { label: o[0], days: o[1] }; }
    $("customWrap").hidden = !chosen.custom; $("autoWrap").hidden = !!chosen.never;
    try { buildChips(); } catch (e) {}
    if (typeof d.remind === "string" && fromLocalInput(d.remind) > Date.now()) { $("remindNew").value = d.remind; newRepeat = cleanRepeat(d.repeat || ""); }
    ta.dispatchEvent(new Event("input", { bubbles: true }));
    refreshMore();
  } finally { draftRestoring = false; }
  return true;
}
/* Entwurf beim Bearbeiten (seit 1.45.88): ungespeicherte Änderungen an einer bestehenden Notiz bleiben über Sperren und App-Ende
   erhalten, genauso verschlüsselt wie der Entwurf oben, mit eigener Bindung. Je Notiz nur, was sich gegenüber der gespeicherten
   Fassung geändert hat: Text samt Titel, Farbe, Anheften, Sperren, Auto-Löschen, Erinnerung, Lese-und-weg, Verweise.
   Bilder, PDFs und Zeichnungen nicht (wie beim Entwurf oben). Nach dem Entsperren öffnet Chiffre die zuletzt bearbeitete Notiz
   wieder im Editor; gilt erst mit "Speichern" (oder Zurück), "Änderungen verwerfen" nimmt ihn weg. */
const EDIT_DRAFT_KEY = "chiffre.draftEdit";
const editDraftAad = () => enc.encode("chiffre-draft-edit-v1");
let editDrafts = {}, editFresh = new Set(), editSeq = 0, editLoaded = false, editDoneGen = -1, editOpen = null;
function openEditLi() { const ta = openId && document.getElementById("edit-" + openId); return ta ? ta.closest("li.note.open") : null; }
function syncOpenEdit() {   // Stand des offenen Editors übernehmen (ungeändert: kein Entwurf)
  if (!key || !openId) return;
  const li = openEditLi(); if (!li || !li._draft) return;
  const d = li._draft();
  if (d) editDrafts[openId] = d; else delete editDrafts[openId];
}
function dropEditDraft(id) {   // gespeichert, verworfen oder gelöscht
  if (!id || !(id in editDrafts)) return;
  delete editDrafts[id]; editFresh.delete(id);
  saveDraftNow();
}
function dropEditDrafts() { editSeq++; editDrafts = {}; editFresh.clear(); lsDel(EDIT_DRAFT_KEY); }
function pruneEditDrafts() {   // Notiz auf anderem Weg gelöscht (Auto-Löschen, Lese-und-weg, Mehrfachauswahl): ihr Entwurf geht mit (seit 1.45.90)
  if (!key || !editLoaded || persistPending || !storageOk) return;   // erst wenn das Löschen wirklich abgelegt ist (seit 1.45.93)
  let gone = false;
  for (const id of Object.keys(editDrafts)) if (!notes.some(x => x.id === id)) { delete editDrafts[id]; editFresh.delete(id); gone = true; }
  if (gone) saveDraftNow();
}
/* Neuer Schlüssel (Passwort ändern, Schlüsselableitung verstärken): die gespeicherten Entwürfe gleich mit dem neuen Schlüssel
   neu verschlüsseln (seit 1.45.90). Sonst passten sie beim nächsten Entsperren nicht mehr und gingen verloren, und eine
   Fassung mit dem alten Schlüssel bliebe liegen. Läuft hinter allen Speichervorgängen, die noch den alten Schlüssel hatten. */
function rekeyDrafts(oldKey, newKey) {
  const wg = wipeGen;
  const job = async () => {
    for (const [sk, aad] of [[DRAFT_KEY, draftAad()], [EDIT_DRAFT_KEY, editDraftAad()]]) {
      let o = null; try { o = JSON.parse(localStorage.getItem(sk) || "null"); } catch (e) {}
      if (!o || typeof o.iv !== "string" || typeof o.ct !== "string") continue;
      try {
        const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: ub64(o.iv), additionalData: aad }, oldKey, ub64(o.ct));
        const iv = crypto.getRandomValues(new Uint8Array(12));
        const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: aad }, newKey, pt);
        if (key === newKey && wg === wipeGen) lsSet(sk, JSON.stringify({ v: 1, iv: b64(iv), ct: b64(new Uint8Array(ct)) }));
      } catch (e) {}   // passt nicht zum alten Schlüssel: so lassen, das Entsperren verwirft ihn
    }
  };
  draftTail = draftTail.then(job, job).catch(() => {});
  return draftTail;
}
function editDraftFor(n) { const d = editDrafts[n.id]; return d && typeof d === "object" ? d : null; }
async function restoreEditDrafts(autoOpen) {
  if (editDoneGen === lockGen) return false;   // je Entsperren nur einmal
  editDoneGen = lockGen;
  const k = key, gen = lockGen;
  let raw = null; try { raw = localStorage.getItem(EDIT_DRAFT_KEY); } catch (e) {}
  let m = null;
  if (raw && k) {
    try {
      const o = JSON.parse(raw);
      const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: ub64(o.iv), additionalData: editDraftAad() }, k, ub64(o.ct));
      m = JSON.parse(dec.decode(pt));
    } catch (e) { if (gen === lockGen && key === k) lsDel(EDIT_DRAFT_KEY); }   // passt nicht (mehr) zum Schlüssel: verwerfen
  }
  if (gen !== lockGen || key !== k) return false;
  editDrafts = {}; editFresh.clear();
  let dropped = 0;
  if (m && typeof m === "object" && !Array.isArray(m)) for (const [id, d] of Object.entries(m)) {
    if (d && typeof d === "object" && notes.some(x => x.id === id)) { editDrafts[id] = d; editFresh.add(id); } else dropped++;   // Notiz inzwischen gelöscht
  }
  editLoaded = true;
  if (dropped) saveDraftNow();
  if (!autoOpen || openId || readId || actEl) return true;
  // die zuletzt bearbeitete Notiz wieder öffnen, so wie sie war
  const id = Object.keys(editDrafts).sort((a, b) => (Number(editDrafts[b].at) || 0) - (Number(editDrafts[a].at) || 0))
    .find(i => { const n = notes.find(x => x.id === i); return n && !n.locked; });
  if (!id) return true;
  showPage("notes");
  startEdit(id);
  return true;
}
let wipeGen = 0;   // zählt jedes Löschen des Tresors: ein Speichern, das davor begann, schreibt danach nichts mehr
function wipeVault() {
  wipeGen++;
  memVault = null;
  // Zuerst der Tresor selbst: bricht die App mittendrin ab, ist das Wichtigste schon weg (Bilder ohne Tresor sind nicht mehr zu entschlüsseln, ihr Salz lag darin)
  try { localStorage.removeItem(STORE_KEY); } catch (e) {}
  dropDraft();   // der verschlüsselte Entwurf gehört zum Tresor
  dropEditDrafts();   // ebenso die Entwürfe beim Bearbeiten
  forgetCards();
  try { const n = nlNative(); if (n) { n.noLockClear("vault"); n.noLockClear("backup"); } } catch (e) {}
  try { const n = window.ChiffreNative; if (n && typeof n.wipeReminders === "function") n.wipeReminders(); } catch (e) {}   // auch geschlummerte Erinnerungen und stehende Meldungen
  clearCaptures();   // noch nicht eingelesene Kamerafotos (liegen kurz unverschlüsselt im Zwischenspeicher)
  dropSharedMedia();   // geteilte Bilder, die noch auf das Entsperren warten
  try { const n = window.ChiffreNative; if (n && typeof n.dropShared === "function") n.dropShared(); } catch (e) {}   // ebenso geteilter Text
  bkCache = null;
  lastExp = null;
  try { if (window.ChiffreNative && window.ChiffreNative.setExpiries) window.ChiffreNative.setExpiries(""); } catch (e) {}
  try { if (window.ChiffreNative && window.ChiffreNative.clearBackupDir) window.ChiffreNative.clearBackupDir(); } catch (e) {}
  try { if (window.indexedDB) imgClear().catch(() => {}); } catch (e) {}
  try {
    [STORE_KEY, "chiffre.lastPw", "chiffre.fails", "chiffre.lastBackup", "chiffre.bkPartial", "chiffre.bkBase", "chiffre.bkSnooze", "chiffre.storeSnooze",
     "chiffre.bkDirSet", "chiffre.bkDirErr", "chiffre.bkDirLast", "chiffre.bkDirSig", "chiffre.bkDirWarn", "chiffre.bioCode", "chiffre.bioLocked", "chiffre.codeFails", "chiffre.duress", "chiffre.codeScramble", "chiffre.codeVib", "chiffre.nolock", "chiffre.tagsym", "chiffre.colors"].forEach(k => localStorage.removeItem(k));
  } catch (e) {}
}
/* Speichern: verschlüsselt wird sofort (mit Schlüssel und Notizen von genau diesem Moment, auch wenn gleich danach gesperrt wird),
   geschrieben wird streng in der Reihenfolge der Aufrufe. So kann ein älterer Stand nie einen neueren überschreiben. */
let persistTail = Promise.resolve();
function persist() {
  const t0 = performance.now(), gen = wipeGen, m = meta;
  const sealing = seal(key, notes, meta);
  sealing.catch(() => {});   // Fehler meldet erst der Schreibschritt
  persistPending++;
  const write = async () => {
    const v = await sealing;
    const t1 = performance.now();
    if (gen !== wipeGen) throw new Error(tr("Tresor gelöscht"));   // währenddessen gelöscht: nichts wieder hinschreiben
    if (meta && m && meta.salt !== m.salt) throw new Error(tr("Das hat nicht geklappt. Bitte erneut versuchen."));   // inzwischen neues Passwort: nichts mit dem alten Schlüssel schreiben
    const ok = saveVault(v);
    const t2 = performance.now();
    showStoreState();
    if (!ok) { diag("speichern-fehlgeschlagen", storeErr + ", " + Math.round(v.ct.length / 1024) + " KB"); throw storeError(); }   // kein Scheinerfolg (seit 1.45.93)
    diag("speichern", "verschlüsseln und warten " + Math.round(t1 - t0) + " ms, ablegen " + Math.round(t2 - t1) + " ms, " + Math.round(v.ct.length / 1024) + " KB");
  };
  const task = persistTail.then(write, write);
  persistTail = task.catch(() => {});   // ein Fehlschlag hält die Warteschlange nicht auf
  task.then(() => { persistPending--; }, () => { persistPending--; });   // vor den Fortsetzungen der Aufrufer: danach gilt der Zähler schon
  return task;
}

/* Sprache: Deutsch ist die Vorlage, Englisch wird beim Anzeigen eingesetzt. Fehlt ein Eintrag, bleibt es Deutsch. */
const EN = {"Dieser Tresor nutzt Einstellungen, die Chiffre nicht kennt. Er wird nicht geöffnet und bleibt unverändert.": "This vault uses settings Chiffre does not know. It will not be opened and stays unchanged.", "Bei Erinnerung und Ablauf": "At reminders and on expiry", "Wie ein Wecker": "Like an alarm clock", "Am meisten bringt eine Sicherung außerhalb des Handys, etwa auf einer SD-Karte, einem USB-Stick oder einem Computer.": "A backup is most useful outside the phone, for example on an SD card, a USB stick or a computer.", "Bedienung": "Handling", "Wie die Notizen aufgelistet werden": "How notes are listed", "Reihenfolge in der Liste": "Order in the list", "Welche Seite Chiffre zuerst zeigt": "Which page Chiffre shows first", "Gleich bearbeiten oder erst lesen": "Edit right away or read first", "Verschlüsselte Datei, nur mit Passwort lesbar": "Encrypted file, readable only with your password", "Chiffre erinnert dich, wenn es Zeit ist": "Chiffre reminds you when it is time", "Automatisch in einen Ordner deiner Wahl": "Automatically into a folder you choose", "Vorhandene Notizen bleiben erhalten": "Existing notes are kept", "Sichern": "Back up", "Klingelt auch im Vibrationsmodus": "Rings even in vibrate mode", "Einstellungen von Android": "Android settings", "Kurz, was heute ansteht": "A short note on what is due today", "Bei Notizen mit automatischem Löschen": "For notes that delete themselves", "Erinnerungen": "Reminders", "Hier legst du fest, wie die Notizenliste aussieht und was beim Antippen einer Notiz passiert. Das ändert nur die Darstellung, keine Notizen.": "Here you set how the note list looks and what happens when you tap a note. This only changes the display, not your notes.", "Die Sicherung ist so verschlüsselt wie dein Tresor und nur mit deinem Passwort lesbar. Sie enthält die Notizen zum Zeitpunkt des Sicherns, auch wenn sie später ablaufen. Am meisten bringt eine Sicherung außerhalb des Handys, etwa auf einer SD-Karte, einem USB-Stick oder einem Computer.": "A backup is encrypted like your vault and readable only with your password. It contains the notes as they were when you backed up, even if they expire later. A backup is most useful outside the phone, for example on an SD card, a USB stick or a computer.", "Hell, dunkel oder wie im System": "Light, dark or like the system", "Akzent- und Hintergrundton": "Accent and background tone", "Textgröße in Notizen und Menüs": "Text size in notes and menus", "Passwort abfragen": "Ask for password", "Trotz Fingerabdruck: nie": "Despite fingerprint: never", "Trotz Fingerabdruck · bis {d}": "Despite fingerprint · by {d}", "Graphit": "Graphite", "Tresor sperren bei Inaktivität": "Lock the vault when inactive", "Schlüssel im Sicherheitschip (StrongBox)": "Key in the security chip (StrongBox)", "Schlüssel in Hardware geschützt": "Key protected by hardware", "Eingeschaltet": "On", "Mit dem Fingerabdruck entsperren": "Unlock with your fingerprint", "Zuerst in den Android-Einstellungen einrichten": "Set it up in Android settings first", "Zusätzlicher Zahlencode": "Extra number code", "An · Tippe hier, um ihn zu ändern": "On · tap here to change it", "Auch wenn der Fingerabdruck an ist": "Even with fingerprint on", "Nach Fehlversuchen löschen": "Erase after failed attempts", "Löscht den Tresor nach falschen Passwörtern": "Erases the vault after wrong passwords", "Das trifft auch dich, wenn du dich vertippst. Danach hilft nur eine Sicherung.": "This also applies to you if you mistype. After that only a backup helps.", "Damit du dein Passwort nicht vergisst, fragt Chiffre es ab und zu statt des Fingerabdrucks ab.": "So you don't forget your password, Chiffre sometimes asks for it instead of the fingerprint.", "Neues Passwort festlegen": "Set a new password", "Chiffre öffnet sich dann ohne Abfrage": "Chiffre then opens without asking", "Notfall & Erweitert": "Emergency & advanced", "Zerstörungscode, Löschen nach Fehlversuchen": "Duress code, erase after failed attempts", "Löschen nach Fehlversuchen": "Erase after failed attempts", "Hilfe": "Help", "Diese Einstellungen ändern nur die Darstellung auf diesem Gerät. Sie gelten sofort und verändern keine Notizen.": "These settings only change how Chiffre looks on this device. They apply at once and do not change any notes.", "Deine Notizen sind immer verschlüsselt. Hier legst du fest, wann sich Chiffre sperrt und wie du es wieder öffnest. Fingerabdruck und Code sind Abkürzungen: Das Passwort öffnet Chiffre immer. Unter „Notfall“ stehen Funktionen, die den Tresor unwiderruflich löschen können.": "Your notes are always encrypted. Here you set when Chiffre locks and how you open it again. Fingerprint and code are shortcuts: your password always opens Chiffre. “Emergency” holds functions that can erase the vault for good.", "Fingerabdruck nutzen": "Use fingerprint", "Nur im dunklen Modus": "Dark mode only", "Sprache der App": "App language", "Anzeige": "Display", "Schutz": "Protection", "Hinweise": "Alerts", "Info": "Info", "Suche und Filter zurücksetzen": "Reset search and filters", "Passphrase vorschlagen": "Suggest a passphrase", "Neu würfeln": "Roll again", "Fünf zufällige Wörter, auf diesem Gerät erzeugt. Schreib sie auf Papier oder merk sie dir. Chiffre kann sie nicht wiederherstellen.": "Five random words, created on this device. Write them on paper or memorise them. Chiffre cannot recover them.", "Übernommen. Tippe sie jetzt unten einmal selbst ab.": "Applied. Now type it once yourself below.", "Eigene Passphrase: am besten 5 bis 6 zufällige Wörter mit Bindestrich.": "Your own passphrase: ideally 5 to 6 random words joined with hyphens.", "Wortlisten für Passphrasen": "Passphrase word lists", "Deutsch: dys2p/wordlists-de (CC0). Englisch: BIP39 (MIT).": "German: dys2p/wordlists-de (CC0). English: BIP39 (MIT).", "Speichern fehlgeschlagen: Der Tresor ist voll. Lösche nicht mehr benötigte Notizen. Deine letzten Änderungen sind noch nicht gespeichert.": "Saving failed: the vault is full. Delete notes you no longer need. Your latest changes are not saved yet.", "Speichern fehlgeschlagen. Deine letzten Änderungen sind noch nicht gespeichert. Bitte versuche es erneut.": "Saving failed. Your latest changes are not saved yet. Please try again.", "Ungespeicherte Änderungen wiederhergestellt.": "Unsaved changes restored.", "Die Bilder dieser Sicherung passen nicht in den Speicher. Am bisherigen Tresor wurde nichts verändert.": "The images of this backup don't fit into storage. Your current vault was left unchanged.", "PDF": "PDF", "PDF, {n} Seiten": "PDF, {n} pages", "PDF entfernen": "Remove PDF", "Diese PDF hat {n} Seiten. Möglich sind höchstens {m}.": "This PDF has {n} pages. The maximum is {m}.", "Diese PDF ist zu groß. Möglich sind höchstens {m} MB.": "This PDF is too large. The maximum is {m} MB.", "Diese PDF hat {n} Seiten, in dieser Notiz ist noch Platz für {m} Bilder.": "This PDF has {n} pages; this note has room for {m} more images.", "Diese PDF ist mit einem Passwort geschützt und kann nicht angehängt werden.": "This PDF is password protected and can't be attached.", "Diese PDF kann nicht gelesen werden.": "This PDF can't be read.", "Das Lesen dieser PDF hat zu lange gedauert und wurde abgebrochen.": "Reading this PDF took too long and was stopped.", "Eine frühere PDF wird noch gelesen oder hängt. Versuche es gleich noch einmal oder starte Chiffre neu.": "An earlier PDF is still being read or is stuck. Try again in a moment or restart Chiffre.", "Die Größe dieser PDF lässt sich nicht feststellen. Speichere sie zuerst auf dem Gerät und versuche es dann noch einmal.": "The size of this PDF can't be determined. Save it on the device first and try again.", "Dunkler Hintergrund": "Dark background", "Standard": "Default", "Echtes Schwarz": "True black", "Echtes Schwarz wirkt nur im dunklen Modus und spart bei OLED-Bildschirmen Strom.": "True black only applies in dark mode and saves power on OLED screens.", "Sperre, Fingerabdruck, Passwort": "Lock, fingerprint, password", "Exportieren und wiederherstellen": "Export and restore", "Hier ist alles verschlüsselt": "Everything here is encrypted", "Notizen, Listen und Erinnerungen. Nur du kannst sie lesen.": "Notes, lists and reminders. Only you can read them.", "Erste Notiz schreiben": "Write your first note", "Zurück": "Back", "Weitere Sicherheitsoptionen": "More security options", "Wiederholung": "Repeat", "Täglich": "Daily", "Wöchentlich": "Weekly", "Monatlich": "Monthly", "Jährlich": "Yearly", "täglich": "daily", "wöchentlich": "weekly", "monatlich": "monthly", "jährlich": "yearly", "Nächste Erinnerung: {when}": "Next reminder: {when}", "Erledigt. Nächste Erinnerung: {when}": "Done. Next reminder: {when}", "Funktionsumfang": "Feature set", "Erweiterte Funktionen": "Advanced features", "Zeigt zusätzliche Funktionen, etwa die Suche in einer Notiz, Verweise und das Sperren einzelner Notizen.": "Shows extra features, such as searching within a note, links and locking individual notes.", "Einfach": "Simple", "In Notiz suchen": "Find in note", "{n} Treffer": "{n} matches", "1 Treffer": "1 match", "Vorheriger Treffer": "Previous match", "Nächster Treffer": "Next match", "Suche schließen": "Close search", "Entwurf verwerfen": "Discard draft", "Wiederholen": "Redo", "Beim Antippen einer Notiz": "When tapping a note", "Lesen": "Read", "Änderungen verwerfen": "Discard changes", "Farbe ändern": "Change color", "Ablauf ändern": "Change expiry", "Keine Erinnerung": "No reminder", "Erinnerung entfernt": "Reminder removed", "Tresor sperren": "Lock vault", "Übernehmen": "Apply", "Notiz": "Note", "Bearbeiten": "Edit", "Farbe · Anheften · Auto-Löschen": "Colour · Pin · Auto-delete", "Erinnerung · Ablauf · Farbe · Sperren": "Reminder · Expiry · Colour · Lock", "Notiz sperren (gegen Bearbeiten und Abhaken)": "Lock note (against editing and ticking off)", "Titel": "Title", "Mehr": "More", "Weniger": "Less", "Eigene Zeit": "Custom time", "Eigener Abstand": "Custom interval", "Erinnern am": "Remind me on", "Notiz ist gesperrt. Zum Lösen erst entsperren (Schloss unten in der Notiz).": "Note is locked. Unlock it first to unpin (lock at the bottom of the note).", "Notiz ist gesperrt. Zum Anheften erst entsperren (Schloss unten in der Notiz).": "Note is locked. Unlock it first to pin (lock at the bottom of the note).", "Notiz ist gesperrt. Für eine Erinnerung erst entsperren (Schloss unten in der Notiz).": "Note is locked. Unlock it first to set a reminder (lock at the bottom of the note).", "Notiz ist gesperrt. Zum Erledigen erst entsperren (Schloss unten in der Notiz).": "Note is locked. Unlock it first to mark it done (lock at the bottom of the note).", "Gesperrt": "Locked", "Gesperrt: zum Bearbeiten erst unten auf das Schloss tippen": "Locked: tap the lock at the bottom first to edit", "Notiz entsperren": "Unlock note", "Notiz sperren": "Lock note", "Notiz gesperrt": "Note locked", "Notiz entsperrt": "Note unlocked", "Notiz ist gesperrt. Zum Bearbeiten erst entsperren (Schloss unten in der Notiz).": "Note is locked. Unlock it first to edit (lock at the bottom of the note).", "Link kopieren": "Copy link", "Als erledigt markieren": "Mark as done", "Erledigt, tippen für wieder offen": "Done, tap to reopen", "Wieder offen": "Open again", "nach Ablauf": "by expiry", "nach Bearbeitung": "by last edit", "Angeheftet, dann zuletzt bearbeitet": "Pinned first, then last edited", "Angeheftet, dann alphabetisch": "Pinned first, then alphabetical", "In 1 Stunde": "In 1 hour", "Heute Abend": "This evening", "Morgen früh": "Tomorrow morning", "Nächste Woche": "Next week", "Erinnerung schnell wählen": "Quick reminder choice", "Einstellungen": "Settings", "Sperren": "Lock", "Passwort": "Password", "Passwort wiederholen": "Repeat password", "Dieses Passwort lässt sich nicht zurücksetzen. Ohne Passwort sind die Notizen nicht lesbar. Gespeichert wird nur auf diesem Gerät. Mit einer Sicherung kannst du Notizen später auf ein anderes Gerät oder in eine neue Installation übertragen.": "This password cannot be reset. Without it your notes cannot be read. Everything is stored on this device only. With a backup you can later move your notes to another device or a new installation.", "Mit Fingerabdruck entsperren": "Unlock with fingerprint", "Sicherung wiederherstellen": "Restore backup", "Tresor löschen": "Delete vault", "Damit werden alle Notizen unwiderruflich gelöscht. Zurückholen kannst du sie nur mit einer Sicherungsdatei. Sicherungen im Sicherungsordner, auf einem Stick oder als exportierte Datei werden nicht mitgelöscht, die musst du selbst entfernen. Tippe zur Bestätigung das Wort": "This deletes all notes permanently. You can only get them back with a backup file. Backups in the backup folder, on a USB stick or exported as a file are not deleted; you have to remove them yourself. To confirm, type the word", "LÖSCHEN": "DELETE", "ein.": "", "Bestätigung": "Confirmation", "Tresor endgültig löschen": "Delete vault for good", "Abbrechen": "Cancel", "Wähle die Sicherungsdatei oder füge ihren Text ein. Dann gib das Passwort ein, das beim Erstellen der Sicherung galt.": "Choose the backup file or paste its text. Then enter the password that was valid when the backup was made.", "Sicherungsdatei": "Backup file",  "Passwort der Sicherung": "Backup password", "Dieser Browser erlaubt kein Speichern. Die Notizen bleiben nur, solange diese Seite offen ist.": "This browser does not allow saving. Your notes only last while this page stays open.", "Jetzt sichern": "Back up now", "In 3 Tagen erinnern": "Remind me in 3 days", "Seiten": "Pages", "Schreiben": "Write", "Notizen": "Notes", "Neue Notiz": "New note", "Text": "Text", "Checkliste": "Checklist", "Ablauf nach": "Expires after", "Läuft in {d} ab": "Expires in {d}", "Läuft am {date} ab": "Expires on {date}", "3 Monaten": "3 months", "Erinnerung {when}": "Reminder {when}", "keine Erinnerung": "no reminder", "Ablaufzeit": "Expiry time", "Datum": "Date", "Farbe": "Color", "Oben anheften": "Pin to top", "Nach Ablauf automatisch löschen": "Delete automatically after expiry", "Verschlüsselt speichern": "Save encrypted", "Notizen durchsuchen": "Search notes", "Suche leeren": "Clear search", "Abgelaufen": "Expired", "Was soll damit passieren?": "What should happen to them?", "Aktiv": "Active", "Angeheftet, dann bald ablaufend": "Pinned first, then expiring soonest", "Schließen": "Close", "Darstellung": "Appearance", "System": "System", "Hell": "Light", "Dunkel": "Dark", "Ansicht der Notizen": "Note layout", "Liste": "List", "Kacheln": "Tiles", "Kompakt": "Compact", "Sortieren nach": "Sort by", "Ablauf": "Expiry", "Beim Öffnen zeigen": "Show on opening", "Farben": "Colors", "Hintergrundbild": "Wallpaper", "Chiffre-Grün": "Chiffre green", "Fingerabdruck": "Fingerprint", "Passwort zur Bestätigung": "Password to confirm", "Fingerabdruck einrichten": "Set up fingerprint", "Fingerabdruck ausschalten": "Turn off fingerprint", "Passwort trotzdem abfragen": "Ask for the password anyway", "Nie": "Never", "Jede Woche": "Every week", "Alle 2 Wochen": "Every 2 weeks", "Alle 4 Wochen": "Every 4 weeks", "Sicherheit": "Security", "Automatisch sperren": "Lock automatically", "Sofort beim Verlassen": "Immediately when leaving", "Nach 1 Minute": "After 1 minute", "Nach 5 Minuten": "After 5 minutes", "Tresor nach Fehlversuchen löschen": "Delete vault after failed attempts", "Aus": "Off", "An": "On", "An · mit Morgen-Überblick": "On · with morning overview", "Zuletzt bearbeitet": "Last edited", "Nach 5 falschen Passwörtern": "After 5 wrong passwords", "Nach 10 falschen Passwörtern": "After 10 wrong passwords", "Nach 20 falschen Passwörtern": "After 20 wrong passwords", "Einschalten": "Turn on", "Benachrichtigungen bei Erinnerung und Ablauf": "Notifications for reminders and expiry", "Vorwarnung vor dem automatischen Löschen": "Warning before automatic deletion", "1 Stunde vorher": "1 hour before", "6 Stunden vorher": "6 hours before", "12 Stunden vorher": "12 hours before", "1 Tag vorher": "1 day before", "Die Benachrichtigungen sind neutral: „Eine Notiz ist abgelaufen“ und, bei Notizen mit automatischem Löschen, „Eine Notiz wird bald gelöscht“. Der Text der Notiz steht nie darin.": "The notifications are neutral: “A note has expired” and, for notes with automatic deletion, “A note will be deleted soon”. The note text is never included.", "Sicherung": "Backup", "Die Sicherung ist so verschlüsselt wie dein Tresor und nur mit deinem Passwort lesbar. Sie enthält die Notizen zum Zeitpunkt des Exports, auch wenn sie später ablaufen. Lösche alte Sicherungen, wenn sie nicht mehr gebraucht werden. Sicherungen aus früheren Versionen sind schwächer geschützt (PBKDF2). Ersetze sie durch neue.": "The backup is encrypted like your vault and can only be read with your password. It contains the notes as of the export, even if they expire later. Delete old backups when you no longer need them. Backups from earlier versions are less strongly protected (PBKDF2). Replace them with new ones.", "Als Datei sichern": "Save as file",  "Ans Sichern erinnern": "Remind me to back up", "Alle 3 Monate": "Every 3 months", "Hinzufügen": "Add", "Sprache": "Language", "Titel (optional)": "Title (optional)", "Erweitert": "Advanced", "Löschen nach {n} Fehlversuchen": "Wipe after {n} failed attempts", "Aus einer Sicherung hinzufügen": "Add from a backup", "Vorhandene Notizen bleiben erhalten.": "Existing notes are kept.", "Aussehen": "Appearance", "Design": "Theme", "Farbschema": "Color scheme", "Notizenliste": "Note list", "Ansicht": "View", "Benachrichtigungen": "Notifications", "Benachrichtigungen bei Erinnerung und Ablauf gibt es nur in der Android-App. Hier erscheinen betroffene Notizen oben, sobald du Chiffre öffnest.": "Notifications for reminders and expiry only exist in the Android app. Here, affected notes appear at the top as soon as you open Chiffre.", "Anhängen": "Attach", "Was willst du festhalten? Mit #Etikett ordnest du Notizen.": "What do you want to keep? Use #label to organize notes.", "Aus: Chiffre fragt beim Ablauf nach. An: Die Notiz wird ohne Nachfrage gelöscht.": "Off: Chiffre asks when it expires. On: the note is deleted without asking.", "Erinnerung": "Reminder", "Diese Notizen warten auf dich": "These notes are waiting for you", "Erinnerung: {when}": "Reminder: {when}", "Erinnert am {when}": "Reminder on {when}", "Erledigt": "Done", "+1 Std.": "+1 hr", "Erinnerung erledigt": "Reminder done", "Erinnerung neu gesetzt: {when}": "Reminder moved to {when}", "Die Erinnerung liegt in der Vergangenheit.": "The reminder is in the past.", "Gespeichert. Der Ablauf wurde hinter die Erinnerung gelegt.": "Saved. The expiry was moved to after the reminder.", "Erinnerung an eine Notiz": "Reminder for a note", "Ohne die Android-App steht die Notiz oben, sobald du Chiffre öffnest. Eine Benachrichtigung gibt es dort nicht.": "Without the Android app, the note appears at the top as soon as you open Chiffre. There is no notification.", "Die Benachrichtigung zeigt keinen Inhalt. Die Notiz steht dann oben, sobald du Chiffre öffnest.": "The notification shows no content. The note then appears at the top when you open Chiffre.", "Benachrichtigungen sind aus. Einschalten unter Einstellungen > Benachrichtigungen. Die Notiz steht trotzdem oben, sobald du Chiffre öffnest.": "Notifications are off. Turn them on under Settings > Notifications. The note still appears at the top when you open Chiffre.", "Schriftgröße": "Text size", "Klein": "Small", "Normal": "Normal", "Groß": "Large", "Sehr groß": "Extra large", "Weitere Optionen": "More options", "Angeheftet": "Pinned", "Löscht automatisch": "Auto-delete", "Passwort anzeigen": "Show password", "Passwort verbergen": "Hide password", "Sperre": "Locking", "Das hat nicht geklappt. Bitte erneut versuchen.": "That did not work. Please try again.", "Zu kurz. Mindestens {n} Zeichen.": "Too short. At least {n} characters.", "Schwach: enthält ein sehr häufiges Muster.": "Weak: contains a very common pattern.", "Schwach. Länger und mit mehr Wörtern wird es besser.": "Weak. Longer and with more words is better.", "Mittel. Mehr Länge macht es deutlich sicherer.": "Fair. More length makes it much safer.", "Stark.": "Strong.", "Mindestens {n} Zeichen.": "At least {n} characters.", "Passwort ändern": "Change password", "Lege ein neues Passwort fest. Notizen und Bilder werden dabei neu verschlüsselt, das dauert einen Moment.": "Set a new password. Notes and images are re-encrypted, which takes a moment.", "Aktuelles Passwort": "Current password", "Neues Passwort": "New password", "Neues Passwort wiederholen": "Repeat new password", "Das aktuelle Passwort ist falsch.": "The current password is wrong.", "Bitte das aktuelle Passwort eingeben.": "Please enter the current password.", "Das neue Passwort ist gleich dem aktuellen.": "The new password is the same as the current one.", "Passwort geändert.": "Password changed.", "Passwort geändert": "Password changed", "Ältere Sicherungen gelten weiter nur mit dem alten Passwort. Lege jetzt eine neue Sicherung an.": "Older backups still only work with the old password. Create a new backup now.", "Der Fingerabdruck wurde ausgeschaltet. Richte ihn unter Fingerabdruck neu ein.": "Fingerprint unlock was switched off. Set it up again under Fingerprint.", "Alle": "All", "Läuft bald ab": "Expiring soon", "In den nächsten 24 Stunden": "In the next 24 hours", "Bild": "Image", "Foto": "Photo", "Bild {n}": "Image {n}", "Bild entfernen": "Remove image", "Bild fehlt": "Image missing", "Vorheriges Bild": "Previous image", "Nächstes Bild": "Next image", "Dieses Bild kann nicht gelesen werden.": "This image cannot be read.", "Dieses Bild ist zu groß.": "This image is too large.", "Diese Bilder sind zu groß.": "These images are too large.", "Diese PDF ist zu umfangreich: Ihre Seiten ergäben zusammen mehr als {m} MB.": "This PDF is too extensive: its pages would add up to more than {m} MB.", "Bilder werden hier nicht unterstützt.": "Images are not supported here.", "Höchstens {n} Bilder pro Notiz.": "At most {n} images per note.", "Insgesamt sind höchstens {n} Bilder möglich.": "At most {n} images in total.", "Die Sicherung ist zu groß. Entferne einige Bilder.": "The backup is too large. Remove some images.", "Zeichnen": "Draw", "Zeichnung": "Drawing", "Zeichnung bearbeiten": "Edit drawing", "Zeichnung entfernen": "Remove drawing", "Fertig": "Done", "Stiftfarbe": "Pen color", "Strichstärke": "Stroke width", "Tinte": "Ink", "Dünn": "Thin", "Mittel": "Medium", "Dick": "Thick", "Radierer": "Eraser", "Alles löschen": "Clear all", "Zeichenfläche": "Drawing area", "Nochmal tippen, um die Änderungen zu verwerfen.": "Tap again to discard the changes.", "Über Chiffre": "About Chiffre", "Entwickelt von": "Developed by", "Kontakt": "Contact", "Quellcode": "Source code", "Kopiert": "Copied", "Alles bleibt auf diesem Gerät. Chiffre sendet nichts ins Internet.": "Everything stays on this device. Chiffre sends nothing to the internet.", "Ohne Ablauf gesetzt": "Set to no expiry", "Rot": "Red", "Orange": "Orange", "Gelb": "Yellow", "Grün": "Green", "Blau": "Blue", "Violett": "Violet", "Keine Farbe": "No color", "1 Stunde": "1 hour", "6 Stunden": "6 hours", "1 Tag": "1 day", "1 Woche": "1 week", "1 Monat": "1 month", "3 Monate": "3 months", "{n} Min.": "{n} min", "{n} Std.": "{n} h", "{n} Tag": "{n} day", "{n} Tagen": "{n} days", "seit {x} abgelaufen": "expired {x} ago", "wird in {x} gelöscht": "deleted in {x}", "läuft in {x} ab": "expires in {x}", "Rückgängig": "Undo", "Speichern fehlgeschlagen.": "Saving failed.", "Oben angeheftet": "Pinned to top", "Nicht mehr angeheftet": "Unpinned", "… und {n} weitere": "… and {n} more", "Angeheftet, zum Lösen tippen": "Pinned, tap to unpin", "Wirklich löschen": "Really delete", "Löschen": "Delete", "+7 Tage": "+7 days", "+30 Tage": "+30 days", "Notiz bearbeiten": "Edit note", "+1 Tag": "+1 day", "Farbe der Notiz": "Note color", "Ablauf neu setzen, gerechnet ab jetzt": "Reset expiry, counted from now", "Speichern": "Save", "Kopieren": "Copy", "Nichts zu kopieren.": "Nothing to copy.", "Kopiert. Die Zwischenablage wird in 30 Sekunden geleert.": "Copied. The clipboard is cleared in 30 seconds.", "Kopieren nicht möglich.": "Copying is not possible.", "Kopieren nicht erlaubt.": "Copying is not allowed.", "Kopiert. Chiffre versucht, die Zwischenablage in 30 Sekunden zu leeren.": "Copied. Chiffre tries to clear the clipboard in 30 seconds.", "1 Notiz wurde automatisch gelöscht": "1 note was deleted automatically", "{n} Notizen wurden automatisch gelöscht": "{n} notes were deleted automatically", "{n} aktiv": "{n} active", "Keine aktiven Treffer.": "No active matches.", "Keine Treffer.": "No matches.", "Keine aktiven Notizen.": "No active notes.", "Verschlüsselt gespeichert": "Saved encrypted", "Der Text darf nicht leer sein.": "The text must not be empty.", "Gespeichert": "Saved", "Gelöscht": "Deleted", "Wiederhergestellt": "Restored", "Deine letzte Sicherung war vor {x}. Geht das Handy verloren, sind ohne Sicherung alle Notizen weg.": "Your last backup was {x} ago. If your phone is lost, all notes are gone without a backup.", "Du hast noch keine Sicherung gespeichert. Geht das Handy verloren, sind ohne Sicherung alle Notizen weg.": "You have not saved a backup yet. If your phone is lost, all notes are gone without a backup.", "Letzte Sicherung: {date}.": "Last backup: {date}.", "Noch keine Sicherung gespeichert.": "No backup saved yet.", "Aus. Falsche Passwörter haben keine Folgen.": "Off. Wrong passwords have no consequences.", "Nach {n} falschen Passwörtern in Folge wird der Tresor auf diesem Gerät gelöscht. Ein richtiges Passwort setzt den Zähler zurück.": "After {n} wrong passwords in a row the vault on this device is deleted. A correct password resets the counter.", "Chiffre sperrt sich, sobald du die App verlässt. Das Auswählen einer Datei zählt nicht als Verlassen.": "Chiffre locks as soon as you leave the app. Picking a file does not count as leaving.", "Chiffre sperrt sich, wenn du die App {x} lang nicht benutzt. Bildschirm aus zählt mit.": "Chiffre locks when you have not used the app for {x}. Screen off counts too.", "1 Minute": "1 minute", "5 Minuten": "5 minutes", "Nach {n} falschen Passwörtern in Folge löscht Chiffre den Tresor unwiderruflich, auch den Fingerabdruck. Das trifft auch dich, wenn du dich vertippst. Danach hilft nur eine Sicherung. Möchtest du das?": "After {n} wrong passwords in a row Chiffre deletes the vault permanently, including the fingerprint. That applies to you too if you mistype. After that only a backup helps. Do you want this?", "Löschen nach Fehlversuchen ist an": "Deleting after failed attempts is on", "Sicherung erstellt": "Backup created",  "Die Datei ist zu groß.": "The file is too large.",  "Das Entschlüsseln hat zu lange gedauert und wurde abgebrochen. Versuche es noch einmal.": "Decrypting took too long and was stopped. Please try again.",  "Ein früheres Teilen ist noch nicht fertig. Versuche es gleich noch einmal.": "An earlier share is not finished yet. Try again in a moment.", "Dieses Bildformat wird nicht unterstützt.": "This image format is not supported.", "Das ist keine gültige Sicherung.": "This is not a valid backup.", "Falsches Passwort oder beschädigte Sicherung.": "Wrong password or damaged backup.", "Diese Sicherung enthält mehr als {n} Notizen und wird nicht übernommen.": "This backup contains more than {n} notes and is not used.", "Zusammen mit deinen Notizen wären es mehr als {n}. Es wurde nichts hinzugefügt.": "Together with your notes that would be more than {n}. Nothing was added.", "1 Notiz hinzugefügt": "1 note added", "{n} Notizen hinzugefügt": "{n} notes added", "Das hat nicht geklappt.": "That did not work.", "Tresor entsperren": "Unlock vault", "Tresor einrichten": "Set up vault", "Gib dein Passwort ein. Die Notizen werden erst dann auf diesem Gerät entschlüsselt.": "Enter your password. Your notes are only decrypted on this device after that.", "Lege ein Passwort fest. Alle Notizen werden damit mit AES-256 verschlüsselt, bevor sie gespeichert werden.": "Choose a password. All notes are encrypted with it using AES-256 before they are saved.", "Tresor anlegen": "Create vault", "Einen Moment …": "One moment …", "Die Passwörter stimmen nicht überein.": "The passwords do not match.", "Beispielnotiz: Diese Notiz läuft in 7 Tagen ab. Dann fragt Chiffre, ob du sie verlängern oder löschen willst. Du kannst sie jederzeit löschen.": "Sample note: this note expires in 7 days. Then Chiffre asks whether you want to extend or delete it. You can delete it at any time.", "Dein Browser unterstützt die Verschlüsselung eventuell nicht.": "Your browser may not support the encryption.", "Falsches Passwort.": "Wrong password.", "Zu viele falsche Passwörter. Der Tresor wurde gelöscht.": "Too many wrong passwords. The vault was deleted.", "Falsches Passwort. Noch 1 Versuch, dann wird der Tresor gelöscht.": "Wrong password. 1 attempt left, then the vault is deleted.", "Falsches Passwort. Noch {n} Versuche, dann wird der Tresor gelöscht.": "Wrong password. {n} attempts left, then the vault is deleted.", "Tresor gelöscht": "Vault deleted", "Benachrichtigungen sind nicht erlaubt. Erlaube sie in den Android-Einstellungen.": "Notifications are not allowed. Allow them in the Android settings.", "Die Erinnerung ist aus.": "The reminder is off.", "Benachrichtigungen sind in Android ausgeschaltet. Erlaube sie in den Android-Einstellungen.": "Notifications are turned off in Android. Allow them in the Android settings.", "Nächste Erinnerung: keine geplant.": "Next reminder: none planned.", "Nächste Erinnerung: {when} Uhr ({kind}). Geplant insgesamt: {count}.": "Next reminder: {when} ({kind}). Planned in total: {count}.", "Vorwarnung vor dem Löschen": "warning before deletion", "Android erlaubt keine genauen Alarme, Benachrichtigungen können sich um Stunden verspäten.": "Android does not allow exact alarms, so notifications can be hours late.", "Bitte einmal das Passwort eingeben. Danach geht der Fingerabdruck wieder.": "Please enter your password once. Then the fingerprint works again.", "Chiffre fragt nur nach dem Passwort, wenn du es selbst eintippst.": "Chiffre only asks for the password when you type it yourself.", "Nächste Passwortabfrage spätestens am {date}.": "Next password prompt at the latest on {date}.", "Die Fingerabdrücke auf dem Gerät haben sich geändert. Gib dein Passwort ein und richte den Fingerabdruck neu ein.": "The fingerprints on this device have changed. Enter your password and set up the fingerprint again.", "Der Fingerabdruck hat nicht geklappt. Nutze das Passwort.": "The fingerprint did not work. Use the password.", "Richte den Fingerabdruck unter Einstellungen > Sicherheit neu ein.": "Set up the fingerprint again under Settings > Security.", "Der Fingerabdruck ist nach zu vielen Fehlversuchen kurz gesperrt. Nutze das Passwort oder versuche es gleich noch einmal.": "The fingerprint is locked for a moment after too many failed attempts. Use the password or try again shortly.", "Richte zuerst in den Android-Einstellungen einen Fingerabdruck ein.": "First set up a fingerprint in the Android settings.", "Der Fingerabdruck entsperrt Chiffre. Das Passwort funktioniert weiterhin. Ändern sich die Fingerabdrücke auf dem Gerät, wird er automatisch abgeschaltet.": "The fingerprint unlocks Chiffre. The password still works. If the fingerprints on the device change, it is turned off automatically.", "Entsperre Chiffre zusätzlich mit deinem Fingerabdruck. Dafür merkt sich Android dein Passwort, geschützt durch den Fingerabdruck. Ohne Fingerabdruck ist es nicht lesbar.": "Also unlock Chiffre with your fingerprint. For that Android remembers your password, protected by the fingerprint. Without the fingerprint it cannot be read.", "Bitte das Passwort eingeben.": "Please enter the password.", "Fingerabdruck ist eingerichtet": "Fingerprint is set up", "Fingerabdruck ist ausgeschaltet": "Fingerprint is turned off", "Fehlercode: {c}": "Error code: {c}", "Android hat die Abfrage abgebrochen. Versuche es noch einmal oder nutze das Passwort.": "Android cancelled the prompt. Try again or use your password.", "Das gemerkte Passwort passt nicht mehr. Gib dein Passwort ein.": "The remembered password no longer fits. Enter your password.", "Farbe der neuen Notiz": "Color of the new note", "{n} ausgewählt": "{n} selected", "Auswahl beenden": "End selection", "Alle auswählen": "Select all", "Auswahl aufheben": "Clear selection", "Angeheftet ({n})": "Pinned ({n})", "Nicht mehr angeheftet ({n})": "Unpinned ({n})", "{n} Notizen gelöscht": "{n} notes deleted", "{n} gesperrte Notizen übersprungen": "{n} locked notes skipped", "1 gesperrte Notiz übersprungen": "1 locked note skipped", "Notiz ist gesperrt. Zum Löschen erst entsperren (Schloss unten in der Notiz).": "Note is locked. Unlock it first to delete (lock at the bottom of the note).", "Punkt ausrücken": "Outdent item", "Punkt einrücken": "Indent item", "Punkt nach oben": "Move item up", "Punkt nach unten": "Move item down", "Erledigte nach unten sortieren": "Sort done items to the bottom", "Erledigte Punkte löschen": "Delete done items", "Erledigte nach unten sortiert": "Done items sorted to the bottom", "Erledigte Punkte gelöscht": "Done items deleted", "Alle Haken entfernen": "Uncheck all", "Alle Haken entfernt": "All unchecked", "Alle abhaken": "Check all", "Alle abgehakt": "All checked", "Ohne Passwort starten": "Start without password", "Tage": "days", "Wochen": "weeks", "Monate": "months", "Jahre": "years", "Abstand": "Interval", "Einheit": "Unit", "alle {n} Tage": "every {n} days", "alle {n} Wochen": "every {n} weeks", "alle {n} Monate": "every {n} months", "alle {n} Jahre": "every {n} years", "Tag": "day", "Woche": "week", "Monat": "month", "Jahr": "year", "Geteilt: steht zum Speichern bereit, {n} nicht übernommen": "Shared: ready to save, {n} not added", "Die geteilte Datei ist nicht mehr lesbar. Bitte noch einmal teilen.": "The shared file can no longer be read. Please share it again.", "Diese Bilder können nicht gelesen werden.": "These images cannot be read.", "Erweitert ist an. Zurück zu Einfach geht hier jederzeit, ohne Rückfrage.": "Advanced is on. You can go back to Simple here at any time, without confirmation.", "Erweitert einschalten?": "Turn on Advanced?", "Erweitert zeigt zusätzliche Werkzeuge, etwa die Suche in einer Notiz, Verweise zwischen Notizen und das Sperren einzelner Notizen.": "Advanced shows extra tools, such as searching within a note, links between notes and locking individual notes.", "Die Menüs werden dadurch etwas voller. Du kannst jederzeit hier in den Einstellungen zu Einfach zurückkehren.": "The menus get a little fuller. You can return to Simple here in the settings at any time.", "Deine Notizen sind verschlüsselt": "Your notes are encrypted", "Chiffre verschlüsselt deine Notizen mit einem Schlüssel, der geschützt in diesem Gerät liegt. Andere Apps kommen nicht an sie heran. Wer dein entsperrtes Handy in der Hand hat, kann sie aber lesen.": "Chiffre encrypts your notes with a key that is kept protected on this device. Other apps can't get at them. But anyone who has your unlocked phone in hand can read them.", "Der Schlüssel liegt im Schlüsselspeicher dieses Geräts (Android-Keystore). Das schützt, wenn jemand die Dateien der App ausliest.": "The key is kept in this device's key store (Android Keystore). This protects you if someone reads the app's files.", "Möchtest du Chiffre zusätzlich mit einem Passwort sperren?": "Do you also want to lock Chiffre with a password?",  "Die Sicherung ist verschlüsselt. Zum Wiederherstellen brauchst du dein Passwort.": "The backup is encrypted. To restore it you need your password.", "Die Sicherung ist mit deinem Sicherungspasswort verschlüsselt. Du brauchst es zum Wiederherstellen.": "The backup is encrypted with your backup password. You need it to restore.", "Beim ersten Sichern legst du ein Sicherungspasswort fest. Damit wird die Sicherung verschlüsselt, und du brauchst es zum Wiederherstellen.": "When you back up for the first time, you set a backup password. It encrypts the backup, and you need it to restore.", "alle 2 Wochen": "every 2 weeks", "alle 4 Wochen": "every 4 weeks", "alle 3 Monate": "every 3 months", "Neues Sicherungspasswort": "New backup password", "Neues Sicherungspasswort wiederholen": "Repeat new backup password", "{x} ist an. Ändern unter Erweitert.": "{x} is on. Change it under Advanced.", "{x} sind an. Ändern unter Erweitert.": "{x} are on. Change them under Advanced.", "und": "and", "Zeichnung öffnen": "Open drawing", "Geteilt: steht zum Speichern bereit": "Shared: ready to save", "Notizen, {n} warten": "Notes, {n} waiting", "Eine Notiz wird in {x} gelöscht": "A note will be deleted in {x}", "{n} Notizen werden bald gelöscht, die erste in {x}": "{n} notes will be deleted soon, the first in {x}", "Ansehen": "View", "Erinnerungen wie ein Wecker": "Reminders like an alarm clock", "Klingelt auch im Vibrationsmodus und wiederholt sich, bis du reagierst. „Nicht stören“ gilt weiter, außer du erlaubst dort Wecker.": "Rings even in vibrate mode and repeats until you respond. Do Not Disturb still applies unless you allow alarms there.", "Ton und Vibration ändern": "Change sound and vibration", "Frühere Fassungen": "Earlier versions", "Verlauf löschen": "Delete history", "Verlauf gelöscht": "History deleted", "Chiffre merkt sich bis zu 5 frühere Fassungen, verschlüsselt wie die Notiz.": "Chiffre keeps up to 5 earlier versions, encrypted like the note.", "Wiederherstellen": "Restore", "Fassung wiederhergestellt": "Version restored", "Erst speichern, dann eine frühere Fassung wählen.": "Save first, then choose an earlier version.", "Notiz verlinken": "Link a note", "Eigene Farbe": "Custom color", "Eigene Farbe hinzufügen": "Add custom color", "Neue Farbe": "New color", "Farbton und Sättigung": "Hue and saturation", "Helligkeit": "Brightness", "Hex-Code": "Hex code", "Entfernen": "Remove", "Wirklich entfernen": "Really remove", "1 Notiz wird farblos.": "1 note loses its color.", "{n} Notizen werden farblos.": "{n} notes lose their color.", "Keine Notiz hat diese Farbe.": "No note has this color.", "1 Bild konnte nicht übernommen werden.": "1 image could not be restored.", "{n} Bilder konnten nicht übernommen werden.": "{n} images could not be restored.", "Notiz nicht mehr da": "Note no longer exists", "Diese Notiz gibt es nicht mehr.": "This note no longer exists.", "Verlinkt von": "Linked from", "Höchstens {n} Verweise pro Notiz.": "At most {n} links per note.", "Es gibt noch keine andere Notiz.": "There is no other note yet.", "1 Verweis": "1 link", "{n} Verweise": "{n} links", "Nächster Überblick: {when}": "Next overview: {when}", "Kein Überblick gestellt. Sind die Benachrichtigungen an?": "No overview scheduled. Are notifications on?", "Schlüssel geschützt im eigenen Sicherheitschip des Geräts (StrongBox).": "Key protected in the device's own security chip (StrongBox).", "Schlüssel geschützt im abgeschirmten Bereich des Prozessors (TEE).": "Key protected in the processor's isolated area (TEE).", "Schlüssel geschützt durch Hardware des Geräts.": "Key protected by the device hardware.", "Achtung: Dieses Gerät schützt den Schlüssel nur per Software, nicht durch Hardware.": "Note: this device protects the key in software only, not in hardware.", "Die sichere Schlüsselableitung (Argon2id) läuft auf diesem Gerät nicht. Chiffre legt deshalb nichts mit schwächerem Schutz an.": "Secure key derivation (Argon2id) does not work on this device. Chiffre therefore does not create anything with weaker protection.", "Morgen-Überblick": "Morning overview", "Uhrzeit": "Time", "Wochentage": "Weekdays", "Mo": "Mon", "Di": "Tue", "Mi": "Wed", "Do": "Thu", "Fr": "Fri", "Sa": "Sat", "So": "Sun", "Eine kurze Benachrichtigung, was heute ansteht, etwa „Heute: 2 Erinnerungen · 1 Notiz läuft ab“. Ohne Inhalt, und nur wenn etwas ansteht.": "A short notification of what is due today, such as “Today: 2 reminders · 1 note expires”. No content, and only when something is due.", "Fokus": "Focus", "Papier": "Paper", "Im Fokus": "In focus", "{k} von {n} Notizen": "{k} of {n} notes", "Gerade steht nichts an.": "Nothing needs your attention right now.", "Alle Notizen": "All notes", "Fokus zeigt nur das Wichtigste: fällige Erinnerungen, Abgelaufenes, Erinnerungen und Ablauf in den nächsten 24 Stunden, und Angeheftetes. Höchstens vier Karten.": "Focus only shows what matters most: due reminders, expired notes, reminders and expiry in the next 24 hours, and pinned notes. At most four cards.", "Papier: warmer Papierton im Hellen, weiches Anthrazit im Dunkeln, gedämpfte Farben. Ruhiger für die Augen.": "Paper: a warm paper tone in light mode, soft charcoal in dark mode, muted colors. Easier on the eyes.", "heute, {t}": "today, {t}", "morgen, {t}": "tomorrow, {t}", "Erinnern: {when}": "Remind: {when}", "Erinnerung setzen: {when}": "Set reminder: {when}", "Vorschlag ausblenden": "Hide suggestion", "Erinnerung beim Speichern: {when}": "Reminder when saved: {when}", "Später erinnert: {when}": "Snoozed to {when}", "Tresor wird geöffnet": "Opening vault", "Chiffre öffnet sich dann ohne Abfrage. Die Notizen bleiben verschlüsselt, aber wer dein entsperrtes Handy hat, kann sie lesen. Ein Passwort kannst du später in den Einstellungen festlegen.": "Chiffre then opens without asking. Your notes stay encrypted, but anyone holding your unlocked phone can read them. You can set a password later in the settings.", "Ohne Passwort": "Without password", "Chiffre öffnet sich ohne Abfrage": "Chiffre opens without asking", "Mit einem Passwort sind Sperre, Fingerabdruck, Code und Zerstörungscode wieder verfügbar.": "With a password, locking, fingerprint, code and panic code are available again.", "Passwort festlegen": "Set password", "Ohne Passwort öffnen": "Open without password", "Chiffre öffnet sich dann ohne Abfrage. Die Notizen bleiben verschlüsselt, der Schlüssel liegt im Schlüsselspeicher dieses Geräts. Wer dein entsperrtes Handy hat, kann sie lesen.": "Chiffre then opens without asking. Your notes stay encrypted; the key is kept in this device's key store. Anyone holding your unlocked phone can read them.", "Fingerabdruck, Code, Zerstörungscode und das Löschen nach Fehlversuchen werden dabei ausgeschaltet. Sicherungen bekommen ein eigenes Sicherungspasswort.": "Fingerprint, code, panic code and deleting after failed attempts are turned off. Backups get their own backup password.", "Der Fingerabdruck und weitere Schutzfunktionen werden dabei ausgeschaltet. Sicherungen bekommen ein eigenes Sicherungspasswort.": "Fingerprint and other protections are turned off. Backups get their own backup password.", "Sicherungspasswort": "Backup password", "Sicherungspasswort wiederholen": "Repeat backup password", "Sicherungspasswort festlegen": "Set backup password", "Sicherungspasswort ändern": "Change backup password", "Sicherungspasswort ist festgelegt. Damit öffnest du die Sicherung auch auf einem anderen Gerät.": "Backup password is set. With it you can open the backup on another device too.", "Sicherungen brauchen ein eigenes Passwort, damit du sie auf einem anderen Gerät öffnen kannst. Lege es jetzt fest.": "Backups need their own password so you can open them on another device. Set it now.", "Die Sicherung ist mit deinem Sicherungspasswort verschlüsselt und nur damit lesbar. Sie enthält die Notizen zum Zeitpunkt des Exports, auch wenn sie später ablaufen. Lösche alte Sicherungen, wenn sie nicht mehr gebraucht werden.": "The backup is encrypted with your backup password and can only be read with it. It contains the notes as of the export, even if they expire later. Delete old backups when you no longer need them.", "Lege zuerst ein Sicherungspasswort fest.": "Set a backup password first.", "Sicherungspasswort festgelegt. Ältere Sicherungen gelten weiter mit ihrem alten Passwort.": "Backup password set. Older backups still work with their old password.", "Passwort festgelegt. Chiffre fragt es ab jetzt beim Öffnen ab.": "Password set. Chiffre asks for it when opening from now on.", "Chiffre öffnet sich jetzt ohne Passwort. Lege unter Sicherung ein Sicherungspasswort fest.": "Chiffre now opens without a password. Set a backup password under Backup.", "Chiffre öffnet sich jetzt ohne Passwort. Beim ersten Sichern legst du ein Sicherungspasswort fest.": "Chiffre now opens without a password. When you first back up, you set a backup password.", "Der Schlüsselspeicher des Geräts ist nicht verfügbar. Lege ein Passwort fest.": "The device's key store is not available. Set a password.", "Der Schlüsselspeicher des Geräts ist nicht verfügbar.": "The device's key store is not available.", "Der gespeicherte Schlüssel lässt sich auf diesem Gerät nicht lesen. Stelle eine Sicherung wieder her oder lösche den Tresor.": "The stored key cannot be read on this device. Restore a backup or delete the vault.", "Nichts zu ändern.": "Nothing to change."};
Object.assign(EN, {"Nach dem Lesen löschen": "Delete after reading", "Nach dem Schließen": "After closing", "Nach 1 Stunde": "After 1 hour", "Lese-und-weg": "Read and gone", "Lese-und-weg-Notiz": "Read-and-gone note", "Jetzt öffnen": "Open now", "Diese Notiz wird gelöscht, sobald du sie schließt.": "This note will be deleted as soon as you close it.", "Diese Notiz wird um {t} Uhr gelöscht (1 Stunde nach dem ersten Öffnen).": "This note will be deleted at {t} (1 hour after it was first opened).", "Diese Notiz wird 1 Stunde nach dem ersten Öffnen gelöscht.": "This note will be deleted 1 hour after it is first opened.", "Eine Lese-und-weg-Notiz wurde gelöscht": "A read-and-gone note was deleted", "{n} Lese-und-weg-Notizen wurden gelöscht": "{n} read-and-gone notes were deleted", "Sobald du die Notiz nach dem ersten Öffnen wieder schließt, ist sie gelöscht. Das gilt auch, wenn sich Chiffre zwischendurch sperrt.": "As soon as you close the note after opening it for the first time, it is deleted. This also applies if Chiffre locks in the meantime.", "Eine Stunde nach dem ersten Öffnen wird die Notiz gelöscht. Ist Chiffre dann gesperrt, geschieht es beim nächsten Entsperren.": "One hour after it is first opened, the note is deleted. If Chiffre is locked by then, it happens at the next unlock.", "Ehrlich gesagt: Ältere Sicherungsdateien enthalten die Notiz weiter. Das Löschen ist kein forensisches Überschreiben des Speichers.": "To be honest: older backup files still contain the note. Deleting is not a forensic overwrite of the storage.", "Die Notiz wird gelöscht, sobald du sie nach dem ersten Öffnen schließt.": "The note is deleted as soon as you close it after opening it for the first time."});
Object.assign(EN, {"Sicherungsordner": "Backup folder", "Chiffre legt die verschlüsselte Sicherung selbst in einem Ordner ab, den du wählst. Es ist eine einzige Datei, sie wird jedes Mal überschrieben. Am meisten bringt ein Ordner außerhalb des Handys, etwa eine SD-Karte, ein USB-Stick oder ein Ordner, den du mit dem Computer abgleichst.": "Chiffre saves the encrypted backup to a folder you choose, by itself. It is a single file that is overwritten each time. A folder outside the phone helps most, such as an SD card, a USB stick or a folder you sync with your computer.", "Ordner wählen": "Choose folder", "Ordner ändern": "Change folder", "Ordner entfernen": "Remove folder", "Kein Ordner gewählt.": "No folder chosen.", "Ordner gewählt.": "Folder chosen.", "Ordner: {name}": "Folder: {name}", "Letzte Sicherung im Ordner: {when}.": "Last backup in the folder: {when}.", "Noch nichts im Ordner gespeichert.": "Nothing saved in the folder yet.", "Der Ordner ist gerade nicht erreichbar. Stick oder Karte einstecken und auf „Jetzt sichern“ tippen.": "The folder is not reachable right now. Insert the stick or card and tap “Back up now”.", "Chiffre darf nicht mehr in den Ordner schreiben. Wähle den Ordner neu.": "Chiffre may no longer write to the folder. Choose the folder again.", "Die Sicherung konnte nicht in den Ordner geschrieben werden.": "The backup could not be written to the folder.", "Sicherung im Ordner gespeichert": "Backup saved to the folder", "Ordner entfernt. Die Datei im Ordner bleibt liegen.": "Folder removed. The file in the folder stays where it is.", "Sicherungsordner: ": "Backup folder: "});
Object.assign(EN, {"Automatisch beim Sperren sichern": "Back up automatically when locking", "Chiffre schreibt dann beim Sperren, aber nur, wenn sich etwas geändert hat. Aus: Chiffre sichert nur, wenn du auf „Jetzt sichern“ tippst.": "Chiffre then writes when locking, but only if something has changed. Off: Chiffre only backs up when you tap “Back up now”."});
Object.assign(EN, {"Verstanden": "Understood", "Auf deinem Handy sind nur noch {mb} MB frei. Chiffre kann dann Notizen oder Bilder eventuell nicht mehr speichern.": "Only {mb} MB are left on your phone. Chiffre may then be unable to save notes or images.", "Der Tresor ist fast voll. Lösche alte Notizen, sonst lässt er sich bald nicht mehr speichern.": "The vault is almost full. Delete old notes, or it soon cannot be saved any more."});
Object.assign(EN, {"Code nach Fingerabdruck": "Code after fingerprint", "Fingerabdruck erkannt. Gib deinen Code ein.": "Fingerprint recognised. Enter your code.", "Code": "Code", "Passwort nutzen": "Use password", "Code (4 bis 8 Ziffern)": "Code (4 to 8 digits)", "Code wiederholen": "Repeat code", "Code einrichten": "Set up code", "Code ändern": "Change code", "Code ausschalten": "Turn off code", "Code ist eingerichtet": "Code is set up", "Code ausgeschaltet": "Code turned off", "Falscher Code. Noch 1 Versuch.": "Wrong code. 1 attempt left.", "Falscher Code. Noch {n} Versuche.": "Wrong code. {n} attempts left.", "Zu viele falsche Codes. Nutze dein Passwort.": "Too many wrong codes. Use your password.", "Der Code besteht aus 4 bis 8 Ziffern.": "The code has 4 to 8 digits.", "Die Codes stimmen nicht überein.": "The codes do not match.", "Dieser Code ist zu einfach. Wähle keine Folge wie 1234 oder 1111.": "This code is too simple. Don't use a sequence like 1234 or 1111.", "Aktiv. Nach dem Fingerabdruck fragt Chiffre deinen Code, auch in Einfach. Nach 5 falschen Codes öffnet nur noch das Passwort.": "On. After the fingerprint, Chiffre asks for your code, also in Simple. After 5 wrong codes, only the password opens it.", "Nach dem Fingerabdruck fragt Chiffre zusätzlich einen Zahlencode. Ohne den Code bleibt der Fingerabdruck wertlos. Das Passwort öffnet immer.": "After the fingerprint, Chiffre also asks for a number code. Without the code the fingerprint is useless. The password always works."});
Object.assign(EN, {"Zerstörungscode": "Panic code", "Dieser Code löscht den Tresor sofort und ohne Rückfrage. Sicherungen auf dem Handy, im Sicherungsordner oder auf einem Stick bleiben bestehen. Im Speicher des Handys können Reste liegen bleiben, und man sieht, dass Chiffre gelöscht wurde. Die rechtliche Lage kann je nach Land heikel sein. Probiere es zuerst mit einem Test-Tresor aus.": "This code deletes the vault immediately and without asking. Backups on the phone, in the backup folder or on a stick remain. Traces can stay in the phone's storage, and it is visible that Chiffre was wiped. The legal situation can be tricky depending on the country. Try it with a test vault first.", "Aktueller Code": "Current code", "Zerstörungscode (4 bis 8 Ziffern)": "Panic code (4 to 8 digits)", "Zerstörungscode wiederholen": "Repeat panic code", "Ich habe die Hinweise gelesen. Gelöscht wird ohne Rückfrage.": "I have read the notes. Deleting happens without asking.", "Zerstörungscode einrichten": "Set up panic code", "Zerstörungscode ändern": "Change panic code", "Zerstörungscode ausschalten": "Turn off panic code", "Zerstörungscode ist eingerichtet": "Panic code is set up", "Zerstörungscode ist ausgeschaltet": "Panic code is turned off", "Bitte den aktuellen Code eingeben.": "Please enter the current code.", "Der Zerstörungscode darf nicht dein Passwort sein.": "The panic code must not be your password.", "Der Zerstörungscode muss sich in mindestens 3 Stellen vom Code unterscheiden.": "The panic code must differ from the code in at least 3 digits.", "Bitte bestätige, dass du die Hinweise gelesen hast.": "Please confirm that you have read the notes.", "Lege den Finger auf, damit Chiffre den aktuellen Code prüfen kann.": "Place your finger so Chiffre can check the current code.", "Der Code nach Fingerabdruck ist nicht eingerichtet.": "The code after fingerprint is not set up.", "Der aktuelle Code ist falsch.": "The current code is wrong.", "Aktiv. Gibst du ihn im Codefeld oder im Passwortfeld ein, löscht Chiffre alles ohne Rückfrage. Er wird ausgeschaltet, sobald du den Code änderst oder ausschaltest.": "On. If you enter it in the code field or the password field, Chiffre deletes everything without asking. It is turned off as soon as you change or turn off the code.", "Ein zweiter Code, der den Tresor sofort löscht. Wähle ihn so, dass du ihn nicht mit deinem echten Code verwechselst.": "A second code that deletes the vault immediately. Choose it so you won't confuse it with your real code."});
Object.assign(EN, {"Tresor auf Argon2id umgestellt": "Vault upgraded to Argon2id", "Schlüsselableitung verstärkt": "Key derivation strengthened", "Verschlüsselung": "Encryption", "Schlüssel aus Passwort": "Key from password"});
Object.assign(EN, {"Entsperren": "Unlock", "Notfall": "Emergency", "Sperre sofort": "Lock immediately", "Sperre nach 1 Minute": "Lock after 1 minute", "Sperre nach 5 Minuten": "Lock after 5 minutes", "Fingerabdruck an": "Fingerprint on", "Fingerabdruck aus": "Fingerprint off", "Code an": "Code on", "Passwortabfrage nie": "Password prompt never", "Passwortabfrage jede Woche": "Password prompt every week", "Passwortabfrage alle {n} Wochen": "Password prompt every {n} weeks", "Zerstörungscode an": "Panic code on", "Nicht eingerichtet": "Not set up", "Fehler, Ordner prüfen": "Error, check the folder", "An, nur von Hand": "On, by hand only", "An, beim Sperren": "On, when locking"});
Object.assign(EN, {"Löscht sich nach dem Lesen": "Deletes itself after reading", "Oder nach dem Lesen löschen": "Or delete after reading", "Die Notiz bleibt, bis sie abläuft oder du sie löschst.": "The note stays until it expires or you delete it.", "Die Notiz wird 1 Stunde nach dem ersten Öffnen gelöscht.": "The note will be deleted 1 hour after it is first opened.", "Version": "Version",  "Das hat gerade nicht geklappt. Versuche es noch einmal oder gib dein Passwort ein.": "That did not work just now. Try again or enter your password."});
Object.assign(EN, {"Etiketten": "Labels", "Dieses Gerät kann den Code nicht öffnen: Sein Android System WebView ist zu alt. Aktualisiere es oder öffne den Code auf einem anderen Gerät.": "This device cannot open the code: its Android System WebView is too old. Update it or open the code on another device.", "App": "App", "Schlüssel": "Key", "E-Mail": "Email", "Website": "Website", "Etiketten verwalten": "Manage labels", "In allen Notizen umbenennen oder entfernen": "Rename or remove in all notes", "Umbenennen": "Rename", "Neuer Name": "New name", "#{t} gibt es schon. Beide werden zusammengelegt.": "#{t} already exists. Both will be merged.", "Aus allen Notizen entfernen": "Remove from all notes", "Die Notizen bleiben, nur das Etikett verschwindet. Danach kannst du es rückgängig machen.": "The notes stay, only the label goes. You can undo it afterwards.", "Nur Buchstaben, Ziffern, - und _, höchstens 30 Zeichen.": "Only letters, digits, - and _, at most 30 characters.", "#{t} steht in 1 Notiz.": "#{t} is in 1 note.", "#{t} steht in {n} Notizen.": "#{t} is in {n} notes.", "#{t} aus 1 Notiz entfernt": "#{t} removed from 1 note", "#{t} aus {n} Notizen entfernt": "#{t} removed from {n} notes", "#{t} in 1 Notiz umbenannt": "#{t} renamed in 1 note", "#{t} in {n} Notizen umbenannt": "#{t} renamed in {n} notes", "1 Notiz": "1 note", "{n} Notizen": "{n} notes", "Ohne Titel": "Untitled", "Ohne Ablauf": "No expiry", "löscht automatisch": "deletes automatically"});
Object.assign(EN, {"Datum und Uhrzeit": "Date and time", "Bitte Datum und Uhrzeit wählen.": "Please choose a date and time.", "Die Zeit liegt in der Vergangenheit.": "That time is in the past.", "Läuft ab am {date}": "Expires on {date}", "Läuft ab am {date} (nach der Erinnerung)": "Expires on {date} (after the reminder)"});
Object.assign(EN, {"Neuer Ablauf, gerechnet ab jetzt": "New expiry, counted from now"});
Object.assign(EN, {"Ein Bild ließ sich nicht lesen. Es wurde nichts geändert, bitte versuche es gleich noch einmal.": "An image could not be read. Nothing was changed, please try again in a moment.", "Ein Bild ließ sich nicht lesen, deshalb wurde die Sicherung nicht gespeichert. Bitte versuche es gleich noch einmal.": "An image could not be read, so the backup was not saved. Please try again in a moment.", "Ein Bild ließ sich nicht lesen, deshalb wurde nichts in den Ordner geschrieben.": "An image could not be read, so nothing was written to the folder."});
Object.assign(EN, {"Ein Bild in der Notiz „{name}“ ist beschädigt und lässt sich nicht öffnen. Es wurde nichts geändert. Entferne das Bild aus der Notiz und versuche es dann noch einmal.": "An image in the note “{name}” is damaged and cannot be opened. Nothing was changed. Remove the image from the note and then try again.", "in der Notiz {name}": "in the note {name}", "in den Notizen {names}": "in the notes {names}", "Die Sicherung im Ordner ist unvollständig.": "The backup in the folder is incomplete.", "Die Sicherung ist gespeichert, aber unvollständig.": "The backup is saved, but incomplete.", "Ein beschädigtes Bild fehlt darin.": "A damaged image is missing from it.", "{n} beschädigte Bilder fehlen darin.": "{n} damaged images are missing from it.", "Ein beschädigtes Bild {where} fehlt darin.": "A damaged image {where} is missing from it.", "{n} beschädigte Bilder {where} fehlen darin.": "{n} damaged images {where} are missing from it.", "Alles andere ist gesichert. Entferne beschädigte Bilder aus ihren Notizen, dann ist die nächste Sicherung wieder vollständig.": "Everything else is backed up. Remove damaged images from their notes, then the next backup will be complete again.", "Unvollständig, siehe Hinweis": "Incomplete, see note", "Deine letzte Sicherung ist unvollständig.": "Your last backup is incomplete.", "Letzte Sicherung: {date}, unvollständig.": "Last backup: {date}, incomplete.", "Letzte vollständige Sicherung: {date}.": "Last complete backup: {date}.", "Noch keine vollständige Sicherung.": "No complete backup yet."});
Object.assign(EN, {"Speichert …": "Saving …"});
Object.assign(EN, {"Als QR-Code teilen": "Share as QR code", "QR-Notiz öffnen": "Open QR note", "Das ist kein Chiffre-Code. Er beginnt mit CF1:.": "This is not a Chiffre code. It starts with CF1:.", "Der Code ist unvollständig oder beschädigt.": "The code is incomplete or damaged.", "Dieser Code stammt aus einer neueren Version von Chiffre. Aktualisiere Chiffre und versuche es dann noch einmal.": "This code comes from a newer version of Chiffre. Update Chiffre and then try again.", "Bitte genau fünf Wörter aus der Wortliste eingeben.": "Please enter exactly five words from the word list.", "Die Wörter passen nicht, oder der Code wurde verändert. Prüfe die Wörter.": "The words don't match, or the code was changed. Check the words.", "Der Code ist zu groß.": "The code is too large.", "Der Code ist beschädigt.": "The code is damaged.", "QR-Code der Notiz": "QR code of the note", "Diese fünf Wörter öffnen den Code. Merk sie dir oder schreib sie auf, und gib sie getrennt vom Code weiter, etwa mündlich.": "These five words open the code. Memorise them or write them down, and pass them on separately from the code, for example by saying them.", "Code kopieren": "Copy code", "Wörter zeigen": "Show words", "Code-Tastenfeld mischen": "Scramble code pad", "Zifferntasten": "Number keys", "Die Zifferntasten liegen dann bei jedem Öffnen und nach jedem falschen Code an anderer Stelle. So verrät die Bewegung deiner Finger den Code nicht, auch nicht einer Kamera, die nur die Hand sieht.": "The number keys are then in a different place each time it opens and after every wrong code. That way the movement of your fingers does not give the code away, not even to a camera that only sees your hand.", "Code zeigen": "Show code", "Bitte eine Sicherungsdatei wählen.": "Please choose a backup file.", "Vibration beim Tippen": "Vibrate on tap", "Jede Taste gibt den gleichen kurzen Tick, so lässt sich nicht erfühlen oder hören, welche Ziffer es war. Ist in Android „Vibration bei Berührung“ aus, vibriert es auch hier nicht.": "Every key gives the same short tick, so nobody can feel or hear which digit it was. If Android's touch vibration is off, it does not vibrate here either.", "Das sind mehr als fünf Wörter.": "That is more than five words.", "Dichteren Code erzeugen": "Make a denser code", "QR-Code erzeugen": "Make QR code", "{b} Byte, QR-Version {v}. Halte die andere Kamera ruhig davor; Chiffre zeigt Wörter und Code nicht gleichzeitig.": "{b} bytes, QR version {v}. Hold the other camera steady in front of it; Chiffre does not show words and code at the same time.", "Zu lang für einen QR-Code: {n} von höchstens {m} Byte. Kürze die Notiz oder teile sie anders.": "Too long for a QR code: {n} of at most {m} bytes. Shorten the note or share it another way.", "Die Notiz ist leer.": "The note is empty.", "Der Code enthält Titel und Text dieser Notiz, verschlüsselt. Wer Code und Wörter hat, kann sie lesen.": "The code contains the title and text of this note, encrypted. Anyone with the code and the words can read it.", "Bilder, Zeichnungen und PDFs kommen nicht mit.": "Images, drawings and PDFs are not included.", "Fünf Wörter": "Five words", "Vorschläge": "Suggestions", "Öffnen": "Open", "„{w}“ steht in keiner Wortliste.": "“{w}” is not in any word list.", "{n} von 5 Wörtern": "{n} of 5 words", "Lies den QR-Code mit deiner Kamera-App und kopiere den Text oder teile ihn an Chiffre. Füge den Code hier ein, er beginnt mit CF1:. Dann die fünf Wörter eingeben.": "Read the QR code with your camera app and copy the text or share it to Chiffre. Paste the code here; it starts with CF1:. Then enter the five words.", "Entschlüsselt: steht zum Speichern bereit": "Decrypted: ready to save"});   // CF1 (1.47.0)
function langPref() { try { const v = localStorage.getItem("chiffre.lang"); if (v === "de" || v === "en") return v; } catch (e) {} return "system"; }
function resolveLang() {
  const p = langPref();
  if (p !== "system") return p;
  const l = String((navigator.languages && navigator.languages[0]) || navigator.language || "de").toLowerCase();
  return l.startsWith("de") ? "de" : "en";
}
let LANG = resolveLang();
/* Passphrase-Vorschlag beim Einrichten (1.45.97): fünf zufällige Wörter aus einer Liste mit genau 2048 Einträgen (11 Bit je Wort,
   kein Modulo-Versatz), gezogen mit crypto.getRandomValues, ohne Netz. Deutsch: dys2p/wordlists-de, de-2048-v1 (CC0, Unlicense
   oder BSD-3). Englisch: BIP39-Wortliste (MIT). Beide unverändert in tools/wordlists; ein paar unschöne Wörter werden nur übersprungen,
   ebenso doppelte. Das kostet weniger als 0,02 Bit; fünf Wörter ergeben rund 55 Bit. */
const WORDS_DE = "abbau abbild abbruch abdruck abend abfall abflug abgas abgrund abitur abkommen ablauf ablehnen abluft abpfiff abreise abriss absage abschied abseits absicht absolut abstand absurd abteil abwarten abwehr abzug achse acht acker adapter ader adler adresse advent affe agent agieren ahnen ahnung ahorn akademie akkord akte aktie aktuell akustik akzent alarm albatros album alge alkohol allee allianz alltag alpen alptraum alter altglas altstadt alufolie amboss ameise ampel amsel amulett analyse ananas anbau anbieten anblick anfang anfrage angabe angel angriff angst anhand anheben anhieb anker anklage ankommt ankunft anlage anleiten anliegen anmelden annehmen annonce anomalie anpassen anregung anruf ansatz anschein ansehen ansicht anspruch anstalt anteil antik antrag antwort anwalt anwesen anwohner anzahl anzeige anzug apfel apotheke apparat appell applaus april aquarell arbeit archiv areal arena argument armband armut aroma arten artikel arzt asche aspekt asphalt atelier atem athlet atlas atom attacke auerhahn aufbau aufgabe auflage aufnahme aufruf aufstand auftrag aufwand aufzug auge august auktion aula ausbruch ausdruck ausflug ausgang auskunft ausnahme aussicht auswahl auszug autark auto avocado baby bach backen baden bagger bahn baldrian balkon ball balsam bambus banane band bank bargeld barsch bart basis bass basteln batterie bauch bauer bauland baum bauplan bausatz baut bauwagen bauzaun beachten beamte bebauung beben becher becken bedarf bedenken bedienen bedroht beenden beere befahren befehl befinden befragen befund begabt begeben beginn begonnen begriff behalten beide beifall beige beihilfe beil bein beirat beispiel beitrag bekannt bekennen beklagen bekommen belasten belegen beliebt belohnen bemerkt benannt benutzen benzin bequem beraten bereich berg bericht beruf bescheid besen besitz besorgen besser bestand besuch beton betrieb bett beule beute bewahren bewegen bewirken bewohner bezahlen bezirk bezog bezug biber bieder biene bier biest bieten bilanz bild billig binden binnen biologie biotonne birgt birke birne bitter blasen blatt blau blech blick blind blitz block blume blut boden bogen bohne bohren boje bolzen bombe bonus boot bord botanik bote boxen boxring boykott brachten brand braten braun brav brechen brei bremsen brennen brett brief brille bringen brisant brokkoli bronze brosche brot bruch bruder brunnen brust bube buch bude budget bunker bunt burg busch busfahrt bussard butter campen caravan chance chaos charme chat chemie chillen chlor chor chrom clever clown code computer couch creme dach damals dame damm dampf danken darm datei dattel datum dauer daumen deal debatte decke defekt defizit dehnen deich delfin delle denkmal depot design dessert detail detektiv deuten devise dezember diagnose dialog dichter dick dieb dienstag diesel digital diktat dilemma dill ding diplomat direktor dirigent diskette distel diverse docht doktor dokument dolch domizil donner doppelt dorf dorn dose dozent drache draht drama dreck drehbuch drei dringend drohne drossel drucker ducken duell duft dunkel dunst durst dusche dynamik ebbe ebene echo echse echt ecke efeu effekt egal ehefrau ehemann ehepaar ehre ehrgeiz ehrlich eichel eidechse eier eigentum eile eimer einblick eindruck einfach eingang einheit einigung einkauf einladen einmal einnahme einrad eins eintritt einzeln eisberg eisdecke eisen eistee eisvogel eiszeit elch elefant elegant element elend elite elle elster eltern empfang ende endlich energie engel engpass enkel enorm ensemble ente entgegen entlang entwurf entzogen epoche erbe erbracht erbse erdbeere erde erdgas erdnuss ereignis erfassen erfinden erfolg erfreuen ergebnis erhalten erheben erholung erinnern erkennen erlauben erlebnis erlitten erneut ernst ernte erobern erproben erregen ersatz ersetzen ersparen erteilen ertrag erwarten erwerben erwiesen erworben erzeugen erzielen esel essen essig esstisch etage etappe etat ethik etikett etliche eule euphorie event ewig exakt examen exil existenz exkurs experte export express extern extrem fabel fabrik fach fackel faden fahne fahrrad faktor falke fallen falsch falter familie fangen fans fantasie farbe farn fasching fass faultier fauna faust favorit faxen fazit februar fechten feder fegen fehler feier feile fein feld fell fels fenchel fenster ferien fern ferse fertig fest fett feucht feuer fichte fieber figur fiktion filiale film filter filz finale finden finger fink finster firma fisch flach flagge flamme flasche fleck fleisch flexibel fliege flink flocke floh flora flucht flugzeug flur fluss flut fokus folge folie fordern forelle formel forst foto foyer fracht frage fraktion frau frech freizeit fremd frequenz freund frieden friseur froh front frosch frucht frust fuchs fund funktion furcht fusion futter gabel galaxie galerie gang ganove gans ganz garage gardine garn garten gasse gast gattung gauner gazelle geben gebiet geboren gebracht geburt gecko gedanke gedicht geduld gefahr gefieder geflecht gegend gegner gehen gehirn geier geige geist geiz gelassen gelb geld gelee gelten gelungen gemacht gemein genau generell genie genug gepard gerade gerecht gericht gern gerste geruch gesamt geschenk gesetz gesicht gespenst gestalt gesund getan getreide gewalt gewerbe gewitter gewonnen giebel gier gift gigant gipfel gips giraffe girlande gitarre gitter glanz glas glatt glaube gleis glitzer globus glocke glut gnade gold golf gondel gorilla grab grad grafik gramm granit gras gratis grau gravur greifen gremium grenze griff grill grinsen groll grotte grube gruft grund gruppe gruselig gulasch gully gummi gunst gurke gurt guthaben haar habgier habicht hacken hafen haft hagel hahn haken halb halde halle halm hals halten hammer hamster hand hanger hantel harfe harke harmonie hart hase haube hauch haufen haus haut hebamme hebel hecht hecke hefe heft heilen heim heiraten heizung hektar held helfen hell helm hemd henkel herbst herd hering herkunft herr herz heute hilfe himbeere himmel hinblick hinsicht hinten hinweis hirse hirte hitze hobel hoch hoffen hohl holen holunder holz honig honorar hopfen horizont horn hose hotel hufeisen huhn hummer humor hund hunger hupe husten hydrant hygiene ideal idee idol idyll igel illegal illusion imbiss imker immun impfen import impuls index indiz infolge ingwer inhalt innen insasse insel institut internet investor irgendwo ironie irrtum isoliert jacht jacke jagd jagen jaguar jahr januar jargon jazz jemand joggen joghurt jubel jugend juli jung juni jurist jury justiz juwel kabarett kabel kabine kaffee kahl kajak kakao kaktus kalender kalt kamera kamin kamm kampf kanal kandidat kanister kanne kante kanu kapelle kapitel kapsel kaputt karneval karotte karriere karte kasse kasten katalog katze kaufhaus kauz kegel kehren keks kelch keller kennen keramik kern kerze kessel ketchup kette keule kiefer kiesel kilo kind kino kiosk kirsche kissen kiste kittel kiwi klage klammer klang klappe klar klasse klavier kleben klee kleid klettern klientel klima klinik klippe klon klopfen klotz klug knapp kneipe knie knochen knopf knoten koala kochen koffer kohle koje kolibri kollege komisch kommen komplett konflikt konkurs konsum kontakt konzert kopf kopie korb korn korrekt kosten krabbe kraft kralle kran kraut krawatte krebs kredit kreis kresse kreuz kriegen krippe krise kritik krokodil krone krug krumm kruste kuchen kugel kuhstall kulisse kultur kunde kunst kupfer kurier kurs kurve kurz kuss kutsche label labor lachen lack laden ladung lager laie lama lamm lampe land lang lappen larve lassen last laterne latte laub lauch laufen laune laut lavendel lawine leben lecker leder leer legen lehm lehnen lehrer leib leicht leid leim leinwand leiste leiter lektor lemming lenken leopard lernen lesen lesung leuchte leute lexikon libelle licht liebe lied liefern liegen lila lilie limette linde lineal linie links lippe liste liter lizenz loch locke logistik lohn lokal lotse loyal luchs luft lunge lupe lustig luxus lyrik machen made magazin magen magie magnet mahnen mais malen mama mango mann mantel marder markt marmor marsch maschine maske masse mast material matrose matte mauer maulwurf maus maximal medaille medizin meer mehl mehrweg meinung meister melden melken melone membran menge mensch mentor merkmal messer metall meter methode miene mieten milan milch milde milieu mimik mineral minigolf minute minze mischung mitglied mitleid mittag mode molch moment monat mond monitor monster montag moos moped moral morgen motiv motor motte mulde mund muschel museum musik muskel muster mutig mutter mythos nacht nacken nadel nagel nahrung name napf narbe narr narzisse nase nashorn nass natter natur nebel negativ nehmen neid neigung nektar nennen nerven nest nett netz neubau neugier neuland neun niedrig niemand nilpferd niveau nobel nochmal norden normal note notfall notiz november nudel null nummer nuss nutzen oase oben objekt obst ofen offen ohne ohren ohrring oktober olive olympia omelett onkel online oper option orange ordnung organ orgel original orkan ortsrand ostern otter oval paar packen paket palast palette palme panda panik papagei papier pappe paprika parade park parole party passage patent pathos patient pause pavian pech pedal pegel peinlich peitsche pelikan pelz pendel perfekt periode perle person pfad pfahl pfanne pfau pfeffer pfeil pferd pfiff pfirsich pflaume pflegen pflicht pflug pforte pfosten pfote phase physik picknick pier pigment pille pilot pilz pinguin pink pinnwand pinsel pinzette pirat piste pixel plakat planet plastik platz pleite plus podest podium poesie pokal politik pollen polster pommes pony pool portrait positiv post pracht praxis preis presse prinzip privat probe produkt profil programm projekt prospekt protest provinz prozent psyche publikum pudding puder puls pulver puma pumpe punkt punsch puppe pute putzen puzzel pyjama pyramide quadrat qualle quark quatsch quelle quer quittung quiz quote rabatt rabe rache radar radio radtour radweg rahmen rakete rampe rand rang ranke raps rasen rassel rast rasur raten ratgeber rathaus ratte rauch raum raupe raus raute razzia reaktion real rebell rechnen reden redner referent reform regal regen region rehkitz reibe reich reifen reihe reim rein reise reiten reiz rekord rektor relativ rennen rentier reporter reptil reserve residenz resonanz respekt rest resultat retten revier rezept rhythmus richtig riechen riegel riesig rind ring rinnsaal risiko riss ritter ritual ritze robbe roboter rock roggen rohbau rohkost rohr rohstoff roller roman rosa rose rosine rost rotkohl rotor rucksack rudel rufen ruhe ruhig ruhm ruine rummel rund runter rute rutsche saal saat sache sack safran saft sagen sahne saison salat salbe saloon salz samen sammeln samstag samt sand sanft saniert sardine satellit satire sattel satz sauber sauer saugen sauna saurier schaf schere schirm schlange schmuck schnee schock schrank schuh schwan sechs seefahrt seehund seekuh seele seestern segel segment sehen seide seife seil seite sektor sekunde sellerie selten semester seminar senden senf senior senken sense serie serum server sessel setzen shop sichel sieb siedlung sieg signal silber simpel singen sinken sinn sirene sirup sitzen skala skandal skelett skizze skript skulptur socke sofa sohle sohn soja solide sollen sommer sonne sorge sorte sozial spachtel spagat spalten spange spargel spaten specht speise spektrum spende sperling speziell spiegel spinne spion spitze sponsor sport sprache sprechen springen sprotte sprung spur stabil stachel stadt stahl stall stamm standort stapel stark station staub stecken steg stehen stein stellen stempel steppe stern stetig steuer stichtag stier stift still stimme stirn stock stoff stolz stoppen storch strand strecke strich strom strumpf stube stuck studium stufe stuhl stumm stunde sturm substanz suche summe sumpf suppe surfen symbol symptome system szenario tabelle tabu tacker tadel tafel tagebuch takt talent talfahrt tango tank tanne tante tanz tapfer tapir tarif tarnen tasche tasse tastatur tatort tatsache taube tauchen tausch taxi team technik teekanne teer teesieb teich teig teilen telefon teller tempo tendenz tennis tenor teppich termin terrasse test teuer text theater thema theorie therapie these tief tier tiger tinte tipp tisch titel tochter toilette toleranz toll tomate tonband tonne topf torbogen torte torwart total tracht tragen training trapez trasse traum treffen treiben trennen treppe tresor treten treu triangel trick trinken trocken trommel tropfen trost trubel truhe trumpf trunk truthahn tuch tukan tulpe tunnel turbine turm turnen tusche typisch ufer uhrwerk umbau umbruch umfang umfeld umfrage umgang umgebung umhang umkreis umland umriss umsatz umschlag umsetzen umsonst umstand umwelt umzug unfall unikat unmut unrat unrecht unruhe unschuld unsinn unten unweit urkunde urlaub ursache ursprung urteil utopie vage vakuum vanille variante vase vater ventil veranda verband verdacht verein verfall verkehr verloren vernunft verrat verstand vertrag verwandt verzicht video vieh viel vier villa virus vision vitamine vitrine vogel voliere voll volumen vorbild vorfall vorgabe vorhang vorlage vorn vorort vorrat vorsicht vortrag vorwurf votum vulkan waage wachs wade waffel wagen waggon wahl wahrheit wald walnuss walross walze wand wanne wanze wappen ware warm warnung warten warze waschen wasser webstuhl wechsel wecker wedel weggabel wehren weich weide wein weisheit weit weizen welken welle welpe welt wende wenig werbung werfen werkzeug wert wesen wespe weste wetter wichtig widder wiegen wiese wild wille wimper wind winkel winter winzig wippe wirbel wirkung wirt wischen wisent wissen witz woche wohl wohnen wolf wolke wolle wort wunder wunsch wurm wurzel zacke zahl zahm zahn zander zange zapfen zart zauber zaun zebra zeche zecke zehe zehn zeichen zeigen zeile zeit zelle zelt zement zensur zentrum zettel zeug ziege ziehen ziel ziffer zimmer zimt zins zipfel zirkus zitat zitrone zocken zollfrei zone zorn zucchini zucker zufall zuflucht zugang zugriff zukunft zunge zusatz zuschlag zustand zutat zwang zweck zwei zwiebel zwilling zwingen zwirn zyklus".split(" ");
const WORDS_EN = "abandon ability able about above absent absorb abstract absurd abuse access accident account accuse achieve acid acoustic acquire across act action actor actress actual adapt add addict address adjust admit adult advance advice aerobic affair afford afraid again age agent agree ahead aim air airport aisle alarm album alcohol alert alien all alley allow almost alone alpha already also alter always amateur amazing among amount amused analyst anchor ancient anger angle angry animal ankle announce annual another answer antenna antique anxiety any apart apology appear apple approve april arch arctic area arena argue arm armed armor army around arrange arrest arrive arrow art artefact artist artwork ask aspect assault asset assist assume asthma athlete atom attack attend attitude attract auction audit august aunt author auto autumn average avocado avoid awake aware away awesome awful awkward axis baby bachelor bacon badge bag balance balcony ball bamboo banana banner bar barely bargain barrel base basic basket battle beach bean beauty because become beef before begin behave behind believe below belt bench benefit best betray better between beyond bicycle bid bike bind biology bird birth bitter black blade blame blanket blast bleak bless blind blood blossom blouse blue blur blush board boat body boil bomb bone bonus book boost border boring borrow boss bottom bounce box boy bracket brain brand brass brave bread breeze brick bridge brief bright bring brisk broccoli broken bronze broom brother brown brush bubble buddy budget buffalo build bulb bulk bullet bundle bunker burden burger burst bus business busy butter buyer buzz cabbage cabin cable cactus cage cake call calm camera camp can canal cancel candy cannon canoe canvas canyon capable capital captain car carbon card cargo carpet carry cart case cash casino castle casual cat catalog catch category cattle caught cause caution cave ceiling celery cement census century cereal certain chair chalk champion change chaos chapter charge chase chat cheap check cheese chef cherry chest chicken chief child chimney choice choose chronic chuckle chunk churn cigar cinnamon circle citizen city civil claim clap clarify claw clay clean clerk clever click client cliff climb clinic clip clock clog close cloth cloud clown club clump cluster clutch coach coast coconut code coffee coil coin collect color column combine come comfort comic common company concert conduct confirm congress connect consider control convince cook cool copper copy coral core corn correct cost cotton couch country couple course cousin cover coyote crack cradle craft cram crane crash crater crawl crazy cream credit creek crew cricket crime crisp critic crop cross crouch crowd crucial cruel cruise crumble crunch crush cry crystal cube culture cup cupboard curious current curtain curve cushion custom cute cycle dad damage damp dance danger daring dash daughter dawn day deal debate debris decade december decide decline decorate decrease deer defense define defy degree delay deliver demand demise denial dentist deny depart depend deposit depth deputy derive describe desert design desk despair destroy detail detect develop device devote diagram dial diamond diary dice diesel diet differ digital dignity dilemma dinner dinosaur direct dirt disagree discover disease dish dismiss disorder display distance divert divide divorce dizzy doctor document dog doll dolphin domain donate donkey donor door dose double dove draft dragon drama drastic draw dream dress drift drill drink drip drive drop drum dry duck dumb dune during dust dutch duty dwarf dynamic eager eagle early earn earth easily east easy echo ecology economy edge edit educate effort egg eight either elbow elder electric elegant element elephant elevator elite else embark embody embrace emerge emotion employ empower empty enable enact end endless endorse enemy energy enforce engage engine enhance enjoy enlist enough enrich enroll ensure enter entire entry envelope episode equal equip era erase erode erosion error erupt escape essay essence estate eternal ethics evidence evil evoke evolve exact example excess exchange excite exclude excuse execute exercise exhaust exhibit exile exist exit exotic expand expect expire explain expose express extend extra eye eyebrow fabric face faculty fade faint faith fall false fame family famous fan fancy fantasy farm fashion fat fatal father fatigue fault favorite feature february federal fee feed feel female fence festival fetch fever few fiber fiction field figure file film filter final find fine finger finish fire firm first fiscal fish fit fitness fix flag flame flash flat flavor flee flight flip float flock floor flower fluid flush fly foam focus fog foil fold follow food foot force forest forget fork fortune forum forward fossil foster found fox fragile frame frequent fresh friend fringe frog front frost frown frozen fruit fuel fun funny furnace fury future gadget gain galaxy gallery game gap garage garbage garden garlic garment gas gasp gate gather gauge gaze general genius genre gentle genuine gesture ghost giant gift giggle ginger giraffe girl give glad glance glare glass glide glimpse globe gloom glory glove glow glue goat goddess gold good goose gorilla gospel gossip govern gown grab grace grain grant grape grass gravity great green grid grief grit grocery group grow grunt guard guess guide guilt guitar gun gym habit hair half hammer hamster hand happy harbor hard harsh harvest hat have hawk hazard head health heart heavy hedgehog height hello helmet help hen hero hidden high hill hint hip hire history hobby hockey hold hole holiday hollow home honey hood hope horn horror horse hospital host hotel hour hover hub huge human humble humor hundred hungry hunt hurdle hurry hurt husband hybrid ice icon idea identify idle ignore ill illegal illness image imitate immense immune impact impose improve impulse inch include income increase index indicate indoor industry infant inflict inform inhale inherit initial inject injury inmate inner innocent input inquiry insane insect inside inspire install intact interest into invest invite involve iron island isolate issue item ivory jacket jaguar jar jazz jealous jeans jelly jewel job join joke journey joy judge juice jump jungle junior junk just kangaroo keen keep ketchup key kick kid kidney kind kingdom kiss kit kitchen kite kitten kiwi knee knife knock know lab label labor ladder lady lake lamp language laptop large later latin laugh laundry lava law lawn lawsuit layer lazy leader leaf learn leave lecture left leg legal legend leisure lemon lend length lens leopard lesson letter level liar liberty library license life lift light like limb limit link lion liquid list little live lizard load loan lobster local lock logic lonely long loop lottery loud lounge love loyal lucky luggage lumber lunar lunch luxury lyrics machine mad magic magnet maid mail main major make mammal man manage mandate mango mansion manual maple marble march margin marine market marriage mask mass master match material math matrix matter maximum maze meadow mean measure meat mechanic medal media melody melt member memory mention menu mercy merge merit merry mesh message metal method middle midnight milk million mimic mind minimum minor minute miracle mirror misery miss mistake mix mixed mixture mobile model modify mom moment monitor monkey monster month moon moral more morning mosquito mother motion motor mountain mouse move movie much muffin mule multiply muscle museum mushroom music must mutual myself mystery myth naive name napkin narrow nasty nation nature near neck need negative neglect neither nephew nerve nest net network neutral never news next nice night noble noise nominee noodle normal north nose notable note nothing notice novel now nuclear number nurse nut oak obey object oblige obscure observe obtain obvious occur ocean october odor off offer office often oil okay old olive olympic omit once one onion online only open opera opinion oppose option orange orbit orchard order ordinary organ orient original orphan ostrich other outdoor outer output outside oval oven over own owner oxygen oyster ozone pact paddle page pair palace palm panda panel panic panther paper parade parent park parrot party pass patch path patient patrol pattern pause pave payment peace peanut pear peasant pelican pen penalty pencil people pepper perfect permit person pet phone photo phrase physical piano picnic picture piece pig pigeon pill pilot pink pioneer pipe pistol pitch pizza place planet plastic plate play please pledge pluck plug plunge poem poet point polar pole police pond pony pool popular portion position possible post potato pottery poverty powder power practice praise predict prefer prepare present pretty prevent price pride primary print priority prison private prize problem process produce profit program project promote proof property prosper protect proud provide public pudding pull pulp pulse pumpkin punch pupil puppy purchase purity purpose purse push put puzzle pyramid quality quantum quarter question quick quit quiz quote rabbit raccoon race rack radar radio rail rain raise rally ramp ranch random range rapid rare rate rather raven raw razor ready real reason rebel rebuild recall receive recipe record recycle reduce reflect reform refuse region regret regular reject relax release relief rely remain remember remind remove render renew rent reopen repair repeat replace report require rescue resemble resist resource response result retire retreat return reunion reveal review reward rhythm rib ribbon rice rich ride ridge rifle right rigid ring riot ripple risk ritual rival river road roast robot robust rocket romance roof rookie room rose rotate rough round route royal rubber rude rug rule run runway rural sad saddle sadness safe sail salad salmon salon salt salute same sample sand satisfy satoshi sauce sausage save say scale scan scare scatter scene scheme school science scissors scorpion scout scrap screen script scrub sea search season seat second secret section security seed seek segment select sell seminar senior sense sentence series service session settle setup seven shadow shaft shallow share shed shell sheriff shield shift shine ship shiver shock shoe shoot shop short shoulder shove shrimp shrug shuffle shy sibling sick side siege sight sign silent silk silly silver similar simple since sing siren sister situate six size skate sketch ski skill skin skirt skull slab slam sleep slender slice slide slight slim slogan slot slow slush small smart smile smoke smooth snack snake snap sniff snow soap soccer social sock soda soft solar soldier solid solution solve someone song soon sorry sort soul sound soup source south space spare spatial spawn speak special speed spell spend sphere spice spider spike spin spirit split spoil sponsor spoon sport spot spray spread spring spy square squeeze squirrel stable stadium staff stage stairs stamp stand start state stay steak steel stem step stereo stick still sting stock stomach stone stool story stove strategy street strike strong struggle student stuff stumble style subject submit subway success such sudden suffer sugar suggest suit summer sun sunny sunset super supply supreme sure surface surge surprise surround survey suspect sustain swallow swamp swap swarm swear sweet swift swim swing switch sword symbol symptom syrup system table tackle tag tail talent talk tank tape target task taste tattoo taxi teach team tell ten tenant tennis tent term test text thank that theme then theory there they thing this thought three thrive throw thumb thunder ticket tide tiger tilt timber time tiny tip tired tissue title toast tobacco today toddler toe together toilet token tomato tomorrow tone tongue tonight tool tooth top topic topple torch tornado tortoise toss total tourist toward tower town toy track trade traffic tragic train transfer trap trash travel tray treat tree trend trial tribe trick trigger trim trip trophy trouble truck true truly trumpet trust truth try tube tuition tumble tuna tunnel turkey turn turtle twelve twenty twice twin twist two type typical ugly umbrella unable unaware uncle uncover under undo unfair unfold unhappy uniform unique unit universe unknown unlock until unusual unveil update upgrade uphold upon upper upset urban urge usage use used useful useless usual utility vacant vacuum vague valid valley valve van vanish vapor various vast vault vehicle velvet vendor venture venue verb verify version very vessel veteran viable vibrant vicious victory video view village vintage violin virtual virus visa visit visual vital vivid vocal voice void volcano volume vote voyage wage wagon wait walk wall walnut want warfare warm warrior wash wasp waste water wave way wealth weapon wear weasel weather web wedding weekend weird welcome west wet whale what wheat wheel when where whip whisper wide width wife wild will win window wine wing wink winner winter wire wisdom wise wish witness wolf woman wonder wood wool word work world worry worth wrap wreck wrestle wrist write wrong yard year yellow you young youth zebra zero zone zoo".split(" ");
const GEN_SKIP = new Set(["blut", "bombe", "gift", "abuse", "blood", "bomb", "gun", "knife", "rifle", "weapon"]);
function genPhrase(n) {
  const list = LANG === "en" ? WORDS_EN : WORDS_DE, out = [], buf = new Uint16Array(8);
  while (out.length < (n || 5)) {
    crypto.getRandomValues(buf);
    for (const v of buf) {
      const w = list[v & 2047];
      if (out.length < (n || 5) && !GEN_SKIP.has(w) && !out.includes(w)) out.push(w);
    }
  }
  return out.join("-");
}
/* CF1 (seit 1.47.0): eine einzelne Notiz als verschlüsselter Text für einen QR-Code. Das Format steht in cf1.js, die Beschreibung
   in docs/CF1.md. Hier nur die Verschlüsselung, mit den vorhandenen Bausteinen: Schlüssel über argonKey (Argon2id mit genau den
   Tresor-Werten), dann AES-256-GCM mit den 30 Kopf-Bytes als AAD. Die Passphrase sind fünf Wörter aus denselben Listen wie beim
   Einrichten (rund 55 Bit). Salt und Nonce sind bei jedem Erzeugen neu. Nichts davon wird protokolliert. */
let cf1Words = null;
function cf1Has(w) { if (!cf1Words) cf1Words = new Set(WORDS_DE.concat(WORDS_EN)); return cf1Words.has(w); }
/** Neue Passphrase für einen Code: fünf zufällige Wörter in der Sprache der App, durch Leerzeichen getrennt */
function cf1Phrase() { return genPhrase(5).split("-").join(" "); }
function cf1Key(norm, kdf, salt) {
  const k = CF1.KDF[kdf];
  if (!k) throw CF1.fail("kdf");
  return argonKey(norm, { v: 2, kdf: "argon2id", m: k.m, t: k.t, p: k.p, salt: b64(salt) });
}
/** Verschlüsseln mit vorgegebenem Salt und Nonce. Nur cf1Export und die Testvektoren rufen das auf. */
async function cf1Seal(note, phrase, salt, nonce, max) {
  const norm = CF1.phrase(phrase, cf1Has);
  if (!norm) throw CF1.fail("passphrase");
  const head = CF1.header(CF1.KDF_STD, salt, nonce);
  const pt = await CF1.frame(note);
  try {
    // zu groß: melden, bevor Argon2 rechnet
    const n = CF1.HEAD + pt.length + CF1.TAG, lim = Math.min(CF1.ABS_MAX, max || CF1.STD_MAX);
    if (n > lim) { const e = CF1.fail("zu-gross"); e.size = n; e.max = lim; throw e; }
    const key = await cf1Key(norm, CF1.KDF_STD, salt);
    const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce, additionalData: head, tagLength: 128 }, key, pt));
    return CF1.encode(head, ct, max);
  } finally { pt.fill(0); }
}
/** Notiz ({title, text}) zu einem CF1-Code. max: Obergrenze der Nutzdaten (Standard 800, höchstens 1200 Bytes). */
function cf1Export(note, phrase, max) {
  return cf1Seal(note, phrase, crypto.getRandomValues(new Uint8Array(CF1.SALT)), crypto.getRandomValues(new Uint8Array(CF1.NONCE)), max);
}
/** CF1-Code mit Passphrase öffnen: gibt {title, text} erst zurück, wenn Echtheit, Rahmen, UTF-8 und Kompression geprüft sind.
    Fehler tragen e.cf1: kein-cf1, base45, zu-kurz, zu-gross, version, kdf, passphrase, entschluesseln, rahmen, utf8, kompression, kompression-fehlt, leer. */
async function cf1Open(code, phrase) {
  const d = CF1.decode(code);
  const norm = CF1.phrase(phrase, cf1Has);
  if (!norm) throw CF1.fail("passphrase");
  const key = await cf1Key(norm, d.kdf, d.salt);
  let pt;
  try { pt = new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: d.nonce, additionalData: d.head, tagLength: 128 }, key, d.ct)); }
  catch (e) { throw CF1.fail("entschluesseln"); }   // falsche Passphrase und jede Veränderung sehen gleich aus
  try { return await CF1.unframe(pt); } finally { pt.fill(0); }
}
/* CF1-Oberfläche (seit 1.47.0, Erweitert). Teilen: „Mehr“ in einer offenen Notiz. Erst stehen die fünf Wörter da, nach dem
   Erzeugen nur noch der QR-Code: so landen Wörter und Code nicht auf demselben Foto. Öffnen: „Hinzufügen“ auf der
   Schreiben-Seite oder ein an Chiffre geteilter Code. Titel und Text kommen dann in die neue Notiz; gespeichert wird erst mit
   „Speichern“, mit Ablauf und Farbe wie bei jeder neuen Notiz. */
function cf1Msg(e) {
  const c = e && e.cf1;
  if (c === "kein-cf1") return tr("Das ist kein Chiffre-Code. Er beginnt mit CF1:.");
  if (c === "base45" || c === "zu-kurz") return tr("Der Code ist unvollständig oder beschädigt.");
  if (c === "version" || c === "kdf") return tr("Dieser Code stammt aus einer neueren Version von Chiffre. Aktualisiere Chiffre und versuche es dann noch einmal.");
  if (c === "passphrase") return tr("Bitte genau fünf Wörter aus der Wortliste eingeben.");
  if (c === "entschluesseln") return tr("Die Wörter passen nicht, oder der Code wurde verändert. Prüfe die Wörter.");
  if (c === "zu-gross") return tr("Der Code ist zu groß.");
  if (c === "rahmen" || c === "utf8" || c === "kompression" || c === "leer") return tr("Der Code ist beschädigt.");
  if (c === "kompression-fehlt") return tr("Dieses Gerät kann den Code nicht öffnen: Sein Android System WebView ist zu alt. Aktualisiere es oder öffne den Code auf einem anderen Gerät.");
  return e && e.kdf && e.message ? e.message : tr("Das hat nicht geklappt. Bitte erneut versuchen.");
}
function cf1Svg(code) {
  const q = QR.make(code);
  const doc = new DOMParser().parseFromString(QR.svg(q, tr("QR-Code der Notiz")), "image/svg+xml");
  return { el: document.importNode(doc.documentElement, true), version: q.version };
}
function cf1SharePanel(n) {
  const sp = splitTitle(n.text || ""), note = { title: sp.title.trim(), text: sp.body };
  const extra = (n.img && n.img.length) || n.draw || (n.pdf && n.pdf.length);
  let phrase = cf1Phrase(), busy = false, max = CF1.STD_MAX;
  const words = h("p", { class: "cf1-words", "aria-live": "polite" }, phrase);
  const roll = h("button", { class: "btn small", type: "button", onclick: () => { if (busy) return; phrase = cf1Phrase(); words.textContent = phrase; } }, tr("Neu würfeln"));   // nicht während des Rechnens: sonst passten Code und Wörter nicht zusammen
  const wordsBox = h("div", { class: "cf1-wbox" }, h("p", { class: "sublabel" }, tr("Diese fünf Wörter öffnen den Code. Merk sie dir oder schreib sie auf, und gib sie getrennt vom Code weiter, etwa mündlich.")), words, h("div", { class: "row" }, roll));
  const msg = h("p", { class: "warnbox", hidden: true });
  const qrBox = h("div", { class: "cf1-qr", hidden: true });
  const info = h("p", { class: "sublabel cf1-info", hidden: true });
  let code = "";
  const copyBtn = h("button", { class: "btn small", type: "button", hidden: true, onclick: () => copyNote(code) }, tr("Code kopieren"));
  // Wörter oder Code, nie beides zugleich (ein Foto des Bildschirms soll nicht beides enthalten)
  const showWords = h("button", { class: "btn small", type: "button", hidden: true, onclick: () => {
    const toWords = wordsBox.hidden;
    wordsBox.hidden = !toWords; roll.hidden = true; qrBox.hidden = toWords; info.hidden = toWords;
    showWords.textContent = tr(toWords ? "Code zeigen" : "Wörter zeigen");
  } }, tr("Wörter zeigen"));
  const dense = h("button", { class: "btn small", type: "button", hidden: true, onclick: () => { max = CF1.ABS_MAX; dense.hidden = true; make(); } }, tr("Dichteren Code erzeugen"));
  const go = h("button", { class: "btn primary", type: "button", onclick: () => make() }, tr("QR-Code erzeugen"));
  async function make() {
    if (busy) return;
    busy = true; go.disabled = true; roll.disabled = true; go.textContent = tr("Einen Moment …"); msg.hidden = true;
    const gen = lockGen;
    try {
      code = await cf1Export(note, phrase, max);
      if (gen !== lockGen || !key) return;
      const q = cf1Svg(code);
      qrBox.replaceChildren(q.el); qrBox.hidden = false;
      const bytes = Math.floor((code.length - 4) / 3) * 2 + ((code.length - 4) % 3 ? 1 : 0);
      info.textContent = tr("{b} Byte, QR-Version {v}. Halte die andere Kamera ruhig davor; Chiffre zeigt Wörter und Code nicht gleichzeitig.", { b: bytes, v: q.version });
      info.hidden = false; copyBtn.hidden = false;
      wordsBox.hidden = true; showWords.hidden = false; go.hidden = true;
    } catch (e) {
      if (e && e.cf1 === "zu-gross") {
        msg.textContent = tr("Zu lang für einen QR-Code: {n} von höchstens {m} Byte. Kürze die Notiz oder teile sie anders.", { n: e.size, m: e.max });
        dense.hidden = !(e.max < CF1.ABS_MAX && e.size <= CF1.ABS_MAX);
      } else msg.textContent = e && e.cf1 === "leer" ? tr("Die Notiz ist leer.") : cf1Msg(e);
      msg.hidden = false;
    } finally { busy = false; go.disabled = false; roll.disabled = false; go.textContent = tr("QR-Code erzeugen"); }
  }
  return h("div", { class: "act-body cf1 cf1-share" },
    h("p", { class: "sublabel" }, tr("Der Code enthält Titel und Text dieser Notiz, verschlüsselt. Wer Code und Wörter hat, kann sie lesen.") + (extra ? " " + tr("Bilder, Zeichnungen und PDFs kommen nicht mit.") : "")),
    wordsBox, go, msg, dense, qrBox, info, h("div", { class: "row" }, showWords, copyBtn));
}
/** Chiffre geht in den Hintergrund: ein offenes QR-Fenster (Code, Wörter, eingegebene Wörter) überlebt das nie */
function cf1Hide() { if (actEl && actEl.querySelector(".cf1")) closeActions(true); }
function cf1Suggest(part) {
  if (!part || part.length < 2) return [];
  const out = [];
  for (const w of WORDS_DE.concat(WORDS_EN)) if (w.startsWith(part) && !out.includes(w)) { out.push(w); if (out.length >= 4) break; }
  return out;
}
function cf1OpenPanel(pre) {
  const code = h("textarea", { class: "mono cf1-code", rows: "3", placeholder: "CF1:…", "aria-label": tr("Code"), autocomplete: "off", autocapitalize: "characters", spellcheck: "false" });
  code.value = pre || "";
  const words = h("input", { type: "text", class: "cf1-in", placeholder: tr("Fünf Wörter"), "aria-label": tr("Fünf Wörter"), autocomplete: "off", autocapitalize: "none", autocorrect: "off", spellcheck: "false" });
  const sug = h("div", { class: "chips cf1-sug", role: "group", "aria-label": tr("Vorschläge") });
  const state = h("p", { class: "sublabel cf1-state", "aria-live": "polite" });
  const msg = h("p", { class: "warnbox", hidden: true });
  const go = h("button", { class: "btn primary", type: "button", onclick: () => open() }, tr("Öffnen"));
  let busy = false;
  const refresh = () => {
    const raw = words.value.normalize("NFC").toLowerCase(), list = raw.split(/[\s\-–—_.,;]+/).filter(Boolean);
    const endsOpen = raw && !/[\s\-–—_.,;]$/.test(raw), part = endsOpen ? list[list.length - 1] : "";
    const bad = list.filter((w, i) => !(endsOpen && i === list.length - 1) && !cf1Has(w));
    state.textContent = bad.length ? tr("„{w}“ steht in keiner Wortliste.", { w: bad[0] }) : list.length > 5 ? tr("Das sind mehr als fünf Wörter.") : tr("{n} von 5 Wörtern", { n: list.length });
    sug.replaceChildren(...(part && !cf1Has(part) ? cf1Suggest(part) : []).map(w => h("button", { class: "chip", type: "button", onclick: () => {
      words.value = raw.replace(/[^\s\-–—_.,;]+$/, "") + w + (list.length < 5 ? " " : ""); refresh(); words.focus();
    } }, w)));
  };
  words.addEventListener("input", refresh);
  words.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); open(); } });
  async function open() {
    if (busy) return;
    const gen = lockGen;
    busy = true; go.disabled = true; go.textContent = tr("Einen Moment …"); msg.hidden = true;
    try {
      const note = await cf1Open(code.value, words.value);
      if (gen !== lockGen || !key) return;
      words.value = ""; code.value = "";
      closeActions();
      cf1Fill(note);
    } catch (e) {
      msg.textContent = cf1Msg(e); msg.hidden = false;
    } finally { busy = false; go.disabled = false; go.textContent = tr("Öffnen"); }
  }
  refresh();
  if (pre) setTimeout(() => { if (words.isConnected) words.focus(); }, 350);
  return h("div", { class: "act-body cf1" },
    h("p", { class: "sublabel" }, tr("Lies den QR-Code mit deiner Kamera-App und kopiere den Text oder teile ihn an Chiffre. Füge den Code hier ein, er beginnt mit CF1:. Dann die fünf Wörter eingeben.")),
    code, words, sug, state, msg, go);
}
/** Entschlüsselte Notiz in den Schreiben-Bildschirm: Titel ins Titelfeld (ist es schon belegt, als Überschrift in den Text), Text dazu */
function cf1Fill(note) {
  const tEl = $("titleNew"), c = $("composer");
  let text = note.text;
  if (note.title) { if (!tEl.value.trim()) { tEl.value = note.title; tEl.dispatchEvent(new Event("input", { bubbles: true })); } else text = "# " + note.title + "\n" + text; }
  c.value = c.value.trim() ? c.value.replace(/\s+$/, "") + "\n\n" + text : text;
  c.dispatchEvent(new Event("input", { bubbles: true }));
  showPage("write");
  writeReady();
  toast("Entschlüsselt: steht zum Speichern bereit");
}
const hasEN = k => Object.prototype.hasOwnProperty.call(EN, k);
function tr(de, vars) {
  let s = LANG === "en" && hasEN(de) ? EN[de] : de;
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  return s;
}
function locale() { return LANG === "en" ? "en-GB" : "de-DE"; }
const i18nItems = [];
function collectI18n() {
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode());) {
    if (n.parentElement && /^(SCRIPT|STYLE)$/.test(n.parentElement.tagName)) continue;
    const key = n.nodeValue.replace(/\s+/g, " ").trim();
    if (key && hasEN(key)) i18nItems.push({ node: n, de: n.nodeValue, key });
  }
  document.querySelectorAll("[placeholder],[aria-label],[title]").forEach(el => ["placeholder", "aria-label", "title"].forEach(a => {
    const v = el.getAttribute(a);
    if (v && hasEN(v)) i18nItems.push({ el, attr: a, de: v, key: v });
  }));
}
function applyDom() {
  document.documentElement.lang = LANG;
  for (const x of i18nItems) {
    const en = LANG === "en";
    if (x.node) {
      const lead = x.de.match(/^\s*/)[0], trail = x.de.match(/\s*$/)[0];
      x.node.nodeValue = en ? lead + EN[x.key] + trail : x.de;
    } else x.el.setAttribute(x.attr, en ? EN[x.key] : x.de);
  }
}

/* Zeit */
let dateFmt = new Intl.DateTimeFormat(locale(), { day: "numeric", month: "short", year: "numeric" });
function span(ms) {
  const a = Math.abs(ms);
  if (a < 3600000) return tr("{n} Min.", { n: Math.max(1, Math.round(a / 60000)) });
  if (a < DAY) return tr("{n} Std.", { n: Math.round(a / 3600000) });
  const d = Math.round(a / DAY);
  return tr(d === 1 ? "{n} Tag" : "{n} Tagen", { n: d });
}
/* Zeitangabe zusammenhalten: "10 Min." und das Wort danach brechen nicht auseinander (kein einzelnes "ab" in der
   letzten Zeile). Umbrochen wird höchstens vor der Zeitangabe, z. B. "läuft in | 10 Min. ab". */
function glue(t, x, before) {
  const nx = x.replace(/ /g, "\u00a0"), q = nx.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  t = t.replace(x, nx);
  // before: das Wort davor anhängen ("seit 2 Tagen | abgelaufen"), sonst das Wort danach ("läuft in | 10 Min. ab")
  return before ? t.replace(new RegExp("^(\\S+) (" + q + ")"), "$1\u00a0$2") : t.replace(new RegExp("(" + q + ") (\\S+)$"), "$1\u00a0$2");
}
function status(n, now) {
  if (isNever(n)) return { cls: "", text: tr("Ohne Ablauf"), frac: 0 };
  const left = n.expires - now;
  if (left <= 0) { const x = span(left); return { cls: "gone", text: glue(tr("seit {x} abgelaufen", { x }), x, true), frac: 0 }; }
  // Gemeinsamer Maßstab für alle Notizen (logarithmisch, 3 Monate = voll): weniger Restzeit = kürzerer Balken
  const HOUR = 3600000, frac = Math.min(1, Math.log(1 + left / HOUR) / Math.log(1 + 90 * DAY / HOUR));
  const x = span(left);
  return { cls: left < 3 * DAY ? "soon" : "", text: glue(autoDel(n) ? tr("wird in {x} gelöscht", { x }) : tr("läuft in {x} ab", { x }), x), frac };
}
/* Anteil der Restzeit dieser Notiz (gerechnet ab dem letzten Setzen des Ablaufs) für den Ring: 1 = gerade gesetzt, 0 = abgelaufen */
function ringFrac(n, now) {
  if (isNever(n)) return 0;
  const total = n.expires - n.created, left = n.expires - now;
  return left <= 0 ? 0 : total > 0 ? Math.min(1, left / total) : 1;
}
/* Ring auf der Karte im Stil des App-Symbols: 13 Segmente mit Lücken, im Uhrzeigersinn heller werdend, Punkt in der Mitte.
   Leuchtende Segmente = Restzeit; abgelaufene Segmente bleiben zart sichtbar. Segmente etwas kürzer als im Logo,
   damit die Lücken auch bei Kartengröße erkennbar bleiben. */
const RING_N = 13;
function ringNode(n, now, st) {
  if (isNever(n)) return null;
  const on = Math.ceil(ringFrac(n, now) * RING_N - 1e-9), ns = "http://www.w3.org/2000/svg", R = 40, ARC = 13 * Math.PI / 180;
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 100 100"); svg.setAttribute("class", "ring " + st.cls); svg.setAttribute("aria-hidden", "true");
  for (let i = 0; i < RING_N; i++) {
    const a0 = (-90 + i * (360 / RING_N)) * Math.PI / 180, a1 = a0 + ARC;
    const p = document.createElementNS(ns, "path");
    p.setAttribute("d", "M" + (50 + R * Math.cos(a0)).toFixed(2) + " " + (50 + R * Math.sin(a0)).toFixed(2) + " A" + R + " " + R + " 0 0 1 " + (50 + R * Math.cos(a1)).toFixed(2) + " " + (50 + R * Math.sin(a1)).toFixed(2));
    if (i >= on) p.setAttribute("class", "off"); else p.setAttribute("opacity", (1 - i * 0.05).toFixed(2));
    svg.append(p);
  }
  const c = document.createElementNS(ns, "circle"); c.setAttribute("cx", "50"); c.setAttribute("cy", "50"); c.setAttribute("r", "8"); svg.append(c);
  return svg;
}
function endOfDay(dateStr) {
  const [y, m, d] = dateStr.split("-").map(Number);
  return new Date(y, m - 1, d, 23, 59, 0).getTime();
}
/* Eigene Ablaufzeit: Datum mit Uhrzeit; ein reines Datum (ältere Eingabe) gilt bis zum Ende des Tages */
function customExpiry(v) { return !v ? 0 : v.indexOf("T") > 0 ? fromLocalInput(v) : endOfDay(v); }
function expWhen(ts) { return new Date(ts).toLocaleString(locale(), { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); }
/* Feld für Datum und Uhrzeit, unsichtbar über einem Chip: ein Tipp öffnet gleich die Auswahl. Vorbelegt mit morgen, gleiche Uhrzeit. */
function ownTimeChip(cur, onPick, pressed) {
  const inp = h("input", { type: "datetime-local", class: "chip-pick", "aria-label": tr("Eigene Zeit") });
  inp.value = toLocalInput(cur > Date.now() && cur < NEVER ? cur : Date.now() + DAY);
  inp.min = toLocalInput(Date.now());
  inp.addEventListener("change", () => {
    const t = fromLocalInput(inp.value); if (!t) return;
    if (t <= Date.now()) { toast("Die Zeit liegt in der Vergangenheit."); return; }
    onPick(t);
  });
  return h("span", { class: "chip chip-own", "aria-pressed": String(!!pressed) }, tr("Eigene Zeit"), inp);
}
/* Ablauf für bestehende Notizen (Lesen, Bearbeiten, Mehrfachauswahl): dieselben Zeiten in derselben Reihenfolge wie beim Schreiben, gerechnet ab jetzt.
   act("days", d) | act("time", ts) | act("never"). bare: nur die Chips (eine eigene Überschrift steht schon darüber). */
function expiryChoices(n, act, bare) {
  const chips = h("div", { class: "chips" },
    options.map(([l, d]) => h("button", { class: "chip", type: "button", onclick: () => act("days", d) }, tr(l)))
      .concat([ownTimeChip(n ? n.expires : 0, t => act("time", t), false),
        h("button", { class: "chip", type: "button", "aria-pressed": String(!!n && isNever(n)), onclick: () => act("never") }, tr("Ohne Ablauf"))]));
  return bare ? chips : h("div", null, h("p", { class: "sublabel", style: "margin-bottom:8px" }, tr("Neuer Ablauf, gerechnet ab jetzt")), chips);
}
function uid() { return crypto.randomUUID ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join(""); }

/* Anzeige */
let undoFn = null; // Rückgängig lebt nur im Arbeitsspeicher
function toast(msg, ms) {
  undoFn = null;
  const t = $("toast"); t.textContent = tr(msg); t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => { t.hidden = true; undoFn = null; }, ms || 2600);
}
function toastUndo(msg, fn) {
  toast(msg, 8000);
  undoFn = fn;
  $("toast").append(h("button", { class: "toast-btn", type: "button", onclick: () => {
    const f = undoFn; undoFn = null; $("toast").hidden = true;
    if (f) f();
  } }, tr("Rückgängig")));
}
function toastAction(msg, label, fn, ms) {   // Hinweis mit einem Knopf, z. B. "Ansehen"
  toast(msg, ms || 8000);
  undoFn = fn;
  $("toast").append(h("button", { class: "toast-btn", type: "button", onclick: () => {
    const f = undoFn; undoFn = null; $("toast").hidden = true;
    if (f) f();
  } }, tr(label)));
}
function show(view) {
  $("lockView").hidden = view !== "lock";
  $("appView").hidden = view !== "app";
  for (const id of ["appView", "lockView"]) {
    const el = $(id); el.classList.remove("fadein");
    if (!el.hidden) { void el.offsetWidth; el.classList.add("fadein"); }
  }
  $("lockBtn").hidden = view !== "app" || noLock();
  $("menuBtn").hidden = view !== "app";
  if (view !== "app") closeMenu();
  $("count").hidden = view !== "app";
  document.body.classList.toggle("nav", view === "app");
}

/* Eigene Notizfarben (Erweitert). Jede Notiz trägt ihre eigene Farbe selbst als Hex-Wert, so kommt sie mit Sicherung
   und Wiederherstellen mit. Die Liste der eigenen Farben liegt mit dem Tresorschlüssel verschlüsselt in den Einstellungen
   (wie die Etiketten-Symbole); Farben, die Notizen tragen, gehören immer dazu. */
const CUSTOM_MAX = 12;
let customPal = [];
async function loadCustomColors() {
  customPal = [];
  const raw = lsGet("chiffre.colors"); if (!raw || !key) return;
  try {
    const o = JSON.parse(raw);
    const a = JSON.parse(dec.decode(await unsealBytes(key, { iv: ub64(o.iv), ct: ub64(o.ct) })));
    if (Array.isArray(a)) customPal = a.filter(isHexColor).slice(0, 40);
  } catch (e) {}
}
async function saveCustomColors() {
  if (!key) return;
  if (!customPal.length) { lsDel("chiffre.colors"); return; }
  const o = await sealBytes(key, enc.encode(JSON.stringify(customPal)));
  lsSet("chiffre.colors", JSON.stringify({ iv: b64(o.iv), ct: b64(new Uint8Array(o.ct)) }));
}
function customColors() {
  const out = customPal.slice();
  for (const n of notes) if (isHexColor(n.color) && !out.includes(n.color)) out.push(n.color);
  return out;
}
function hexRgb(h) { const v = parseInt(h.slice(1), 16); return [v >> 16 & 255, v >> 8 & 255, v & 255]; }
function rgbHex(r, g, b) { return "#" + [r, g, b].map(v => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0")).join(""); }
function rgbHsl([r, g, b]) {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  if (!d) return [0, 0, l];
  const s = d / (1 - Math.abs(2 * l - 1));
  const h = mx === r ? ((g - b) / d + (g < b ? 6 : 0)) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h * 60, s, l];
}
function hslRgb(h, s, l) {
  const c = (1 - Math.abs(2 * l - 1)) * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = l - c / 2;
  const [r, g, b] = h < 60 ? [c, x, 0] : h < 120 ? [x, c, 0] : h < 180 ? [0, c, x] : h < 240 ? [0, x, c] : h < 300 ? [x, 0, c] : [c, 0, x];
  return [(r + m) * 255, (g + m) * 255, (b + m) * 255];
}
function rgbHsv([r, g, b]) {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  const h = !d ? 0 : mx === r ? 60 * (((g - b) / d) % 6) : mx === g ? 60 * ((b - r) / d + 2) : 60 * ((r - g) / d + 4);
  return [(h + 360) % 360, mx ? d / mx : 0, mx];
}
function hsvRgb(h, s, v) {
  const c = v * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = v - c;
  const [r, g, b] = h < 60 ? [c, x, 0] : h < 120 ? [x, c, 0] : h < 180 ? [0, c, x] : h < 240 ? [0, x, c] : h < 300 ? [x, 0, c] : [c, 0, x];
  return [(r + m) * 255, (g + m) * 255, (b + m) * 255];
}
function relLum([r, g, b]) { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); }
function inkFor(rgb) { const L = relLum(rgb); return (1.05 / (L + 0.05)) >= ((L + 0.05) / 0.0603) ? "#ffffff" : "#1a1a1a"; }   // 0.0603 = Helligkeit von #1a1a1a + 0.05
// Aus einer gewählten Farbe die Töne für hell und dunkel ableiten, wie bei den festen Farben: hell ein zarter Grund, dunkel ein satter, Schrift immer lesbar
function customShades(hex) {
  const [h, s0, l0] = rgbHsl(hexRgb(hex)), s = Math.min(s0, 0.9);
  const lb = hslRgb(h, Math.min(s, 0.75), 0.86);
  const db = hslRgb(h, s, Math.max(0.3, Math.min(0.55, l0)));
  return { lb: rgbHex(...lb), la: hex, li: relLum(lb) > 0.45 ? "var(--on-surface)" : inkFor(lb), db: rgbHex(...db), da: rgbHex(...hslRgb(h, s, 0.74)), di: inkFor(db) };
}
let customCss = "";
function applyCustomColors() {
  const list = customColors();
  let light = "", darkM = "", darkT = "", sw = "";
  const sel = (c, pre) => [pre + '.note[data-c="' + c + '"]', pre + 'body.tidy #pageWrite[data-c="' + c + '"]'].join(",");
  for (const c of list) {
    const t = customShades(c), dv = "{--nb:" + t.db + ";--na:" + t.da + ";--ni:" + t.di + "}";
    light += sel(c, "") + "{--nb:" + t.lb + ";--na:" + t.la + ";--ni:" + t.li + "}";
    darkM += sel(c, ':root:not([data-theme="light"]) ') + dv;
    darkT += sel(c, ':root[data-theme="dark"] ') + dv;
    sw += '.sw[data-c="' + c + '"]{--swc:' + c + "}";
  }
  const css = light + sw + (darkM ? "@media (prefers-color-scheme: dark){" + darkM + "}" + darkT : "");
  if (css === customCss) return;
  customCss = css;
  let el = $("customColors");
  if (!el) { el = document.createElement("style"); el.id = "customColors"; document.head.append(el); }
  el.textContent = css;
}
// Farbe überall umstellen: gespeicherte Notizen, Liste, offene Seiten (eine offene Bearbeitung behält ihren Text)
async function changeCustom(old, nu) {
  const prevPal = customPal.slice();
  const i = customPal.indexOf(old);   // an derselben Stelle bleiben
  customPal = customPal.filter(c => c !== old);
  if (nu && !customPal.includes(nu)) customPal.splice(i < 0 ? customPal.length : i, 0, nu);
  const hits = [], prevNew = newColor;
  for (const n of notes) if (n.color === old) { n.color = nu || ""; hits.push(n); }
  if (newColor === old) newColor = nu || "";
  if (hits.length) {
    try { await persist(); }
    catch (e) {   // nicht abgelegt (seit 1.45.93): Notizen und Farbliste wie vorher
      hits.forEach(n => { n.color = old; }); customPal = prevPal; newColor = prevNew;
      applyCustomColors(); if (!openId) render(); toast("Speichern fehlgeschlagen."); return;
    }
  }
  try { await saveCustomColors(); } catch (e) { toast("Speichern fehlgeschlagen."); }
  applyCustomColors();
  document.querySelectorAll('[data-c="' + old + '"]').forEach(el => { if (el.classList.contains("sw")) return; if (nu) el.dataset.c = nu; else delete el.dataset.c; });
  if (!openId) render();
}
function longPress(el, onTap, onLong) {
  let t = 0, fired = false, sx = 0, sy = 0;
  const cancel = () => clearTimeout(t);
  el.addEventListener("pointerdown", e => { fired = false; sx = e.clientX; sy = e.clientY; cancel(); t = setTimeout(() => { fired = true; haptic("long"); onLong(); }, 480); });
  el.addEventListener("pointermove", e => { if (Math.abs(e.clientX - sx) > 8 || Math.abs(e.clientY - sy) > 8) cancel(); });
  ["pointerup", "pointercancel", "pointerleave"].forEach(ev => el.addEventListener(ev, cancel));
  el.addEventListener("contextmenu", e => e.preventDefault());
  el.addEventListener("click", e => { if (fired) { fired = false; e.preventDefault(); return; } onTap(); });
}

function colorPicker(current, onPick, label) {
  let cur = cleanColor(current);
  const wrap = h("div", { class: "swatches", role: "group", "aria-label": label });
  const mark = () => wrap.querySelectorAll(".sw[data-c]").forEach(x => x.setAttribute("aria-pressed", String((x.dataset.c || "") === cur)));
  const pick = id => { cur = id; mark(); onPick(cur); };
  const fixed = [["", "Keine Farbe"]].concat(NOTE_COLORS).map(([id, name]) => {
    const b = h("button", { class: "sw" + (id ? "" : " none"), type: "button", "data-c": id, "aria-label": tr(name), });
    b.addEventListener("click", () => pick(id));
    return b;
  });
  const customSw = c => {
    const b = h("button", { class: "sw", type: "button", "data-c": c, "aria-label": tr("Eigene Farbe") + " " + c.slice(1).toUpperCase(), "aria-pressed": "false" });
    longPress(b, () => pick(c), () => { if (advMode()) colorDialog(c, async res => {
      if (!res || (!res.remove && res.hex === c)) return;
      const nu = res.remove ? "" : res.hex;
      await changeCustom(c, nu);
      const was = cur === c; if (was) cur = nu;
      build(); if (was) onPick(cur);
    }); });
    return b;
  };
  const build = () => {
    wrap.replaceChildren(...fixed);
    applyCustomColors();
    if (!advMode()) { if (isHexColor(cur)) wrap.append(h("span", { class: "sw-sep", }), customSw(cur)); mark(); return; }   // in Einfach bleibt eine vorhandene eigene Farbe sichtbar
    const list = customColors();
    wrap.append(h("span", { class: "sw-sep", }), ...list.map(customSw));
    if (list.length < CUSTOM_MAX) {
      const add = h("button", { class: "sw-add", type: "button", "aria-label": tr("Eigene Farbe hinzufügen") }, "+");
      add.addEventListener("click", () => colorDialog(null, async res => {
        if (!res || !res.hex) return;
        if (!customPal.includes(res.hex)) { customPal.push(res.hex); try { await saveCustomColors(); } catch (e) {} }
        build(); pick(res.hex);
        const sw = wrap.querySelector('.sw[data-c="' + res.hex + '"]'); if (sw) sw.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" });
      }));
      wrap.append(add);
    }
    mark();
  };
  build();
  return wrap;
}

/* Farbdialog wie bei NotallyX: Farbrad (Farbton, Sättigung), Helligkeit, Hex-Code, Vorgaben */
const COLOR_PRESETS = ["#f7b3ad", "#fcc983", "#fff3b5", "#b0cde0", "#d4e4ee", "#b2ddd5", "#e0f2d6", "#d3bfdc", "#f6bfd1", "#f4e3df", "#e8e2d4", "#cfd8dc"];
let colorDlg = null;
function closeColorDlg(res) {
  const d = colorDlg; if (!d) return;
  colorDlg = null;
  const { el, panel, scrim, done } = d;
  if (reducedMotion() || !panel.animate) el.remove();
  else {
    el.style.pointerEvents = "none";
    const from = panel.style.transform || "none", sOp = scrim.style.opacity || "1";   // nach dem Zurückwischen: von der Wischlage aus weiter
    const a = panel.animate([{ transform: from }, { transform: (from === "none" ? "" : from + " ") + "translateY(100%)" }], { duration: 240, easing: EASE_OUT, fill: "forwards" });
    scrim.animate([{ opacity: sOp }, { opacity: 0 }], { duration: 240, fill: "forwards" });
    a.onfinish = () => el.remove(); setTimeout(() => el.remove(), 400);
  }
  checkBack();
  if (done) done(res || null);
}
function colorDialog(hex, done) {
  closeColorDlg(null);
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  let [hh, ss, vv] = hex ? rgbHsv(hexRgb(hex)) : [150, 0.4, 0.85];
  const cur = () => rgbHex(...hsvRgb(hh, ss, vv));
  const scrim = h("div", { class: "cdlg-scrim" });
  const cv = h("canvas", { class: "cdlg-wheel", width: "480", height: "480", });
  const knob = h("span", { class: "cdlg-knob" });
  const wheel = h("div", { class: "cdlg-wheelwrap", role: "slider", "aria-label": tr("Farbton und Sättigung") }, cv, knob);
  const bright = h("input", { type: "range", min: "0", max: "100", step: "1", class: "cdlg-bright", "aria-label": tr("Helligkeit") });
  const prev = h("span", { class: "cdlg-prev" });
  const hexIn = h("input", { type: "text", class: "cdlg-hex", maxlength: "7", spellcheck: "false", autocomplete: "off", autocapitalize: "characters", "aria-label": tr("Hex-Code") });
  const presets = h("div", { class: "cdlg-presets" }, ...COLOR_PRESETS.map(c => {
    const b = h("button", { type: "button", class: "cdlg-pre", "aria-label": c.slice(1).toUpperCase() }); b.style.background = c;
    b.addEventListener("click", () => { [hh, ss, vv] = rgbHsv(hexRgb(c)); sync(); });
    return b;
  }));
  let armed = false;
  const rm = hex ? h("button", { type: "button", class: "btn quiet cdlg-rm" }, tr("Entfernen")) : null;
  const cancel = h("button", { type: "button", class: "btn quiet" }, tr("Abbrechen"));
  const save = h("button", { type: "button", class: "btn primary" }, tr("Speichern"));
  const hint = h("p", { class: "sublabel cdlg-hint", hidden: true });
  const panel = h("div", { class: "cdlg-panel", role: "dialog", "aria-modal": "true", "aria-label": tr(hex ? "Farbe ändern" : "Neue Farbe") },
    h("h2", { class: "cdlg-title" }, tr(hex ? "Farbe ändern" : "Neue Farbe")),
    wheel, bright, h("div", { class: "cdlg-hexrow" }, prev, h("span", { class: "cdlg-hash", "aria-hidden": "true" }, "#"), hexIn),
    presets, hint,
    h("div", { class: "cdlg-btns" }, rm || h("span"), h("div", { class: "cdlg-btns-r" }, cancel, save)));
  const el = h("div", { class: "cdlg" }, scrim, panel);
  document.body.append(el);
  colorDlg = { el, panel, scrim, done };
  checkBack();
  const ctx = cv.getContext("2d");
  const draw = () => {
    const W = cv.width, r = W / 2;
    ctx.clearRect(0, 0, W, W);
    ctx.save(); ctx.beginPath(); ctx.arc(r, r, r, 0, Math.PI * 2); ctx.clip();
    if (ctx.createConicGradient) {
      const g = ctx.createConicGradient(0, r, r);
      for (let i = 0; i <= 12; i++) g.addColorStop(i / 12, "hsl(" + (i * 30) + ",100%,50%)");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, W);
    }
    const w = ctx.createRadialGradient(r, r, 0, r, r, r); w.addColorStop(0, "#fff"); w.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = w; ctx.fillRect(0, 0, W, W);
    ctx.restore();   // das Rad bleibt immer voll hell; die Helligkeit zeigt nur das Farbfeld (wie bei NotallyX)
  };
  const sync = (fromHex) => {
    const c = cur();
    const a = hh * Math.PI / 180;
    knob.style.left = (50 + Math.cos(a) * ss * 50) + "%"; knob.style.top = (50 + Math.sin(a) * ss * 50) + "%";
    knob.style.background = c;
    bright.value = String(Math.round(vv * 100));
    bright.style.setProperty("--cdlg-top", rgbHex(...hsvRgb(hh, ss, 1)));
    prev.style.background = c;
    if (!fromHex) hexIn.value = c.slice(1).toUpperCase();
    wheel.setAttribute("aria-valuetext", c.toUpperCase());
    if (armed) { armed = false; rm.textContent = tr("Entfernen"); hint.hidden = true; }
  };
  const fromPoint = e => {
    const b = wheel.getBoundingClientRect(), r = b.width / 2;
    const dx = e.clientX - b.left - r, dy = e.clientY - b.top - r;
    hh = (Math.atan2(dy, dx) * 180 / Math.PI + 360) % 360; ss = Math.min(1, Math.hypot(dx, dy) / r);
    sync();
  };
  wheel.addEventListener("pointerdown", e => { e.preventDefault(); wheel.setPointerCapture(e.pointerId); fromPoint(e); });
  wheel.addEventListener("pointermove", e => { if (wheel.hasPointerCapture(e.pointerId)) fromPoint(e); });
  bright.addEventListener("input", () => { vv = (+bright.value || 0) / 100; sync(); });
  hexIn.addEventListener("input", () => {
    const v = hexIn.value.replace(/[^0-9a-f]/gi, "").slice(0, 6);
    if (hexIn.value !== v.toUpperCase() && hexIn.value.replace("#", "").toUpperCase() !== v.toUpperCase()) hexIn.value = v.toUpperCase();
    if (v.length === 6) { [hh, ss, vv] = rgbHsv(hexRgb("#" + v.toLowerCase())); sync(true); }
  });
  scrim.addEventListener("click", () => closeColorDlg(null));
  cancel.addEventListener("click", () => closeColorDlg(null));
  save.addEventListener("click", () => closeColorDlg({ hex: cur() }));
  if (rm) rm.addEventListener("click", () => {
    if (!armed) {
      const n = notes.filter(x => x.color === hex).length;
      armed = true; rm.textContent = tr("Wirklich entfernen"); hint.hidden = false;
      hint.textContent = n === 1 ? tr("1 Notiz wird farblos.") : n ? tr("{n} Notizen werden farblos.", { n }) : tr("Keine Notiz hat diese Farbe.");
      return;
    }
    closeColorDlg({ remove: true });
  });
  draw(); sync();
  if (!reducedMotion() && panel.animate) {
    panel.animate([{ transform: "translateY(100%)" }, { transform: "none" }], { duration: 380, easing: EASE_IN });
    scrim.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300 });
  }
}

function checkIcon() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", "M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z");
  svg.append(p);
  return svg;
}
function bellIcon() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", "M12 22c1.1 0 2-.9 2-2h-4c0 1.1.9 2 2 2zm6-6v-5c0-3.07-1.63-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5s-1.5.67-1.5 1.5v.68C7.64 5.36 6 7.92 6 11v5l-2 2v1h16v-1l-2-2z");
  svg.append(p);
  return svg;
}
async function dismissRemind(id, done) {
  const n = notes.find(x => x.id === id); if (!n) return;
  const rep = !!n.repeat && hasRemind(n), was = noteCopy(n);
  if (rep) advanceRepeat(n, Math.max(Date.now(), n.remind)); else n.remindDone = true;   // eine Serie geht zum nächsten Termin weiter (auch vorab erledigt: dieser Termin entfällt)
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  render();
  toast(rep ? tr(done ? "Erledigt. Nächste Erinnerung: {when}" : "Nächste Erinnerung: {when}", { when: whenLabel(n.remind) }) : "Erinnerung erledigt");
}
function finishDue(id) {   // "Erledigt" an einer fälligen Notiz: bei einer Serie nur dieser Termin, sonst die ganze Notiz
  const n = notes.find(x => x.id === id);
  if (n && n.repeat && hasRemind(n)) dismissRemind(id, true); else setDone(id, true);
}
async function snoozeRemind(id, ms) {
  const n = notes.find(x => x.id === id); if (!n) return;
  const was = noteCopy(n);
  n.remind = Date.now() + ms; delete n.remindDone; guardExpiry(n);
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  render();
  toast(tr("Erinnerung neu gesetzt: {when}", { when: whenLabel(n.remind) }));
}
/* Spürbare Rückmeldung: in der Android-App über die Ansicht (folgt der Systemeinstellung, keine Berechtigung nötig), im Browser über navigator.vibrate */
function haptic(kind) {
  const n = window.ChiffreNative;
  try { if (n && typeof n.haptic === "function") { n.haptic(kind || "tick"); return; } } catch (e) {}
  try { if (navigator.vibrate) navigator.vibrate(kind === "reject" ? [18, 50, 18] : kind === "long" ? 22 : kind === "confirm" ? 14 : 8); } catch (e) {}
}
/* Ist gerade etwas offen, das Zurück schließt? (gleiche Reihenfolge wie window.chiffreBack) */
// „Tresor löschen“ auf dem Sperrbildschirm offen (seit 1.47.0 schließt Zurück es wie „Abbrechen“; löschen kann Zurück nie)
function wipeOpen() { return !$("lockView").hidden && !$("wipeBox").hidden; }
function canGoBack() {
  return !!(wipeOpen() || colorDlg || iv.open || dr.open || !$("menuSheet").hidden || actEl || selecting() || openId || readId || (document.body.classList.contains("tidy") && curPage === "write" && !$("appView").hidden));
}
let backOn = null, backOut = null;   // backOut: gerade per Zurückwischen losgelassen (Richtung), für die Ausgleit-Bewegung
function checkBack() {
  const n = window.ChiffreNative; if (!n || typeof n.setBackActive !== "function") return;
  let v = false; try { v = canGoBack(); } catch (e) {}
  if (v === backOn) return;
  backOn = v; try { n.setBackActive(v); } catch (e) {}
}
/* Kaltstart: Die Android-Hülle hält ihren Startbildschirm, bis die Seite fertig ist, und lässt dann das echte Android-Logo an die Stelle
   des Rings gleiten (deshalb meldet die Seite, wo der Ring sitzt). Der Ring blendet ein, während das Logo ankommt und ausblendet.
   Kein Nachbau des Logos: dessen Farbe (etwa grau bei designbasierten Symbolen) und Lage bestimmt Android. */
function runIntro() {
  // Android 12+: der Startbildschirm bleibt stehen, bis die Seite meldet, dass sie gezeichnet ist. Gemeldet wird erst
  // nach zwei Bildern, sonst blendet Android auf eine noch leere Fläche aus (sichtbare Lücke). Gleitet das Logo des
  // Startbildschirms in den Ring, steht der Ring schon fertig darunter: keine eigene Einblendung, die hinterherhinkt.
  const lr = document.querySelector("#lockView .lock-ring"), n = window.ChiffreNative, shown = lr && !$("lockView").hidden;
  const glide = !!(n && typeof n.readyAt === "function" && shown && !reducedMotion());
  if (shown && !n && lr.animate && !reducedMotion())
    lr.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 320, delay: 80, easing: EASE, fill: "backwards" });
  const tell = () => {
    try {
      if (glide) {
        const r = lr.getBoundingClientRect();
        n.readyAt((r.left + r.width / 2) / innerWidth, (r.top + r.height / 2) / innerHeight, r.width / innerWidth);
      } else if (n && typeof n.ready === "function") n.ready();
    } catch (e) { try { n.ready(); } catch (x) {} }
  };
  if (!n) return false;
  let done = false;
  const once = () => { if (!done) { done = true; tell(); } };
  try { requestAnimationFrame(() => requestAnimationFrame(once)); } catch (e) { once(); }
  setTimeout(once, 600);
  return glide;
}
/* Sperrbildschirm: der Ring aus dem Logo. Während der Schlüssel berechnet wird, laufen die Segmente reihum; bei falschem Passwort wackelt er. */
function lockAnim(on) {
  const v = $("lockView"); if (!v) return;
  if (on) lockAnim.t0 = performance.now(); else v.classList.remove("opened");
  v.classList.toggle("unlocking", !!on);
}
/* Vor dem Öffnen: der Ring läuft mindestens eine Runde (sonst ist er nach 0,4 Sekunden Rechnung kaum zu sehen) und leuchtet zum Schluss kurz ganz auf */
async function lockFinish() {
  const v = $("lockView");
  if (!v || v.hidden || !v.classList.contains("unlocking") || reducedMotion()) return;
  const left = 560 - (performance.now() - (lockAnim.t0 || 0));   // eine volle Runde
  if (left > 0) await new Promise(r => setTimeout(r, left));
  v.classList.add("opened");
  await new Promise(r => setTimeout(r, 150));
}
function lockShake() {
  const v = $("lockView"); if (!v) return;
  v.classList.remove("shake"); void v.offsetWidth; v.classList.add("shake");
  clearTimeout(lockShake.t); lockShake.t = setTimeout(() => v.classList.remove("shake"), 500);
}
function logoSvg() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 100 100"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", "logo");
  const N = 13, R = 34;
  for (let i = 0; i < N; i++) {
    const a0 = (-90 + i * (360 / N)) * Math.PI / 180, a1 = a0 + 17 * Math.PI / 180;
    const d = "M" + (50 + R * Math.cos(a0)).toFixed(2) + " " + (50 + R * Math.sin(a0)).toFixed(2) +
      " A" + R + " " + R + " 0 0 1 " + (50 + R * Math.cos(a1)).toFixed(2) + " " + (50 + R * Math.sin(a1)).toFixed(2);
    const arc = document.createElementNS(ns, "path");
    arc.setAttribute("d", d); arc.setAttribute("class", "seg");
    arc.setAttribute("opacity", (1 - i * 0.065).toFixed(2));
    svg.append(arc);
  }
  const dot = document.createElementNS(ns, "circle");
  dot.setAttribute("cx", "50"); dot.setAttribute("cy", "50"); dot.setAttribute("r", "5"); dot.setAttribute("class", "mid");
  svg.append(dot);
  return svg;
}
function emptyFirst() {
  return h("li", { class: "empty first" },
    logoSvg(),
    h("b", { class: "wm" }, "Chiffre"),
    h("strong", {}, tr("Hier ist alles verschlüsselt")),
    h("span", {}, tr("Notizen, Listen und Erinnerungen. Nur du kannst sie lesen.")),
    h("button", { class: "btn primary", type: "button", id: "emptyWrite", onclick: () => showPage("write") }, tr("Erste Notiz schreiben")));
}
function pinIcon() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", "M16 9V4h1c.55 0 1-.45 1-1s-.45-1-1-1H7c-.55 0-1 .45-1 1s.45 1 1 1h1v5c0 1.66-1.34 3-3 3v2h5.97v7l1 1 1-1v-7H19v-2c-1.66 0-3-1.34-3-3z");
  svg.append(path);
  return svg;
}
async function togglePin(id) {
  const n = notes.find(x => x.id === id); if (!n) return;
  if (n.locked) { toast(n.pinned ? "Notiz ist gesperrt. Zum Lösen erst entsperren (Schloss unten in der Notiz)." : "Notiz ist gesperrt. Zum Anheften erst entsperren (Schloss unten in der Notiz)."); return; }   // Anheften und Lösen nennen ihr eigenes Wort (seit 1.45.92)
  const was = noteCopy(n);
  n.pinned = !n.pinned; haptic("tick");
  if (n.pinned) delete n.sink; else n.sink = Date.now();
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  render();
  if (n.pinned) { toast("Oben angeheftet"); return; }
  // Lösen kann die Notiz weit nach unten schicken: ein Tipp auf "Rückgängig" heftet sie wieder an
  toastUndo(tr("Nicht mehr angeheftet"), async () => {
    const m = notes.find(x => x.id === id);
    if (!key || !m || m.locked || m.pinned) return;
    const mw = noteCopy(m);
    m.pinned = true; delete m.sink;
    try { await persist(); } catch (e) { noteBack(m, mw); render(); toast("Speichern fehlgeschlagen."); return; }
    render(); toast("Oben angeheftet");
  });
}
/* Checklisten: Zeilen der Form "[ ] Text" und "[x] Text" im Notiztext */
const CK_LINE = /^\s*\[( |x|X)\]( |$)/;
/* Für Enter: jede Zeile, die CK_LINE als Punkt erkennt (auch "[ ]" ohne Text und mit Sonderzeichen wie Zeilentrennern im Text) */
const CK_ITEM = /^(\s*)\[( |x|X)\](?: ([^\n]*))?$/;
const HEAD_LINE = /^\s*#\s+(.*\S.*)$/;   // "# Überschrift" (mit Leerzeichen, sonst wäre es ein Etikett)
function isChecklist(text) {   // enthält die Notiz mindestens einen Listenpunkt? Text und Listen dürfen gemischt sein
  return text.split("\n").some(l => CK_LINE.test(l));
}
/* Titel: die erste Zeile "# Titel" im Notiztext. Eigenes Feld beim Schreiben und Bearbeiten. */
function splitTitle(text) {
  const lines = text.split("\n");
  const i = lines.findIndex(x => x.trim());
  const m = i >= 0 ? HEAD_LINE.exec(lines[i]) : null;
  if (!m) return { title: "", body: text };
  return { title: m[1], body: lines.slice(i + 1).join("\n").replace(/^\n+/, "") };
}
function joinTitle(title, body) {
  const t = title.replace(/\s+/g, " ").trim();
  return t ? "# " + t + (body.trim() ? "\n" + body : "") : body;
}
function plainNode(n, isOpen) {
  const lines = n.text.split("\n");
  const i = lines.findIndex(x => x.trim());
  const m = i >= 0 ? HEAD_LINE.exec(lines[i]) : null;
  if (!m) return h("span", { class: "note-text" }, isOpen ? n.text : hitSnippet(n.text));
  const rest = lines.slice(i + 1).join("\n").replace(/^\n+/, "");
  return h("span", { class: "note-text" }, h("span", { class: "nh" }, m[1]), rest ? h("span", null, isOpen ? rest : hitSnippet(rest)) : null);
}
/* Suche: Treffer im Notiztext hervorheben (wie mit einem Textmarker). Steht der Treffer weit hinten, zeigt die Vorschau die Stelle mit dem Treffer. */
function searchTerm() { return searchQ.trim().toLowerCase(); }
function hitSnippet(text) {
  const q = searchTerm(); if (!q) return text;
  const at = text.toLowerCase().indexOf(q);
  if (at < 120) return text;   // steht ohnehin in der Vorschau
  let from = text.lastIndexOf("\n", at) + 1;   // Anfang der Zeile mit dem Treffer, höchstens 50 Zeichen davor
  if (at - from > 50) { from = text.indexOf(" ", at - 50) + 1; if (from <= 0 || from > at) from = at; }
  return "… " + text.slice(from);
}
function markHits(el) {
  const q = searchTerm(); if (!el || !q) return el;
  const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), list = [];
  while (walk.nextNode()) if (walk.currentNode.nodeValue.toLowerCase().includes(q)) list.push(walk.currentNode);
  for (const t of list) {
    const v = t.nodeValue, low = v.toLowerCase(), frag = document.createDocumentFragment();
    let pos = 0, at;
    while ((at = low.indexOf(q, pos)) >= 0) {
      if (at > pos) frag.append(v.slice(pos, at));
      frag.append(h("mark", { class: "hit" }, v.slice(at, at + q.length)));
      pos = at + q.length;
    }
    if (pos < v.length) frag.append(v.slice(pos));
    t.replaceWith(frag);
  }
  return el;
}
/* Checklisten: Unterpunkte (Einrücken um zwei Leerzeichen), Verschieben, Erledigte nach unten */
const CK_MAXL = 3;
const ckIs = l => CK_LINE.test(l);
const ckDone = l => /^\s*\[(x|X)\]/.test(l);
const ckLevel = l => Math.min(CK_MAXL, Math.floor(/^[ \t]*/.exec(l)[0].replace(/\t/g, "  ").length / 2));
const ckOut1 = l => l.replace(/^( {1,2}|\t)/, "");
function ckEnd(lines, i) { const d = ckLevel(lines[i]); let j = i + 1; while (j < lines.length && ckIs(lines[j]) && ckLevel(lines[j]) > d) j++; return j; }
function ckSibs(lines, i) {   // Geschwisterlauf um Zeile i: Start und die Punkte (samt Unterpunkten) auf gleicher Stufe
  const d = ckLevel(lines[i]); let s = i, e = i + 1;
  while (s > 0 && ckIs(lines[s - 1]) && ckLevel(lines[s - 1]) >= d) s--;
  while (e < lines.length && ckIs(lines[e]) && ckLevel(lines[e]) >= d) e++;
  const sibs = [];
  for (let k = s; k < e;) { if (ckLevel(lines[k]) === d) { const en = ckEnd(lines, k); sibs.push({ s: k, e: en, done: ckDone(lines[k]) }); k = en; } else k++; }
  return { s, sibs };
}
function ckMoveBlock(lines, s, e, p) {   // Block [s,e) vor die Originalposition p setzen; order[neu] = alt
  const idx = lines.map((_, k) => k), blk = idx.slice(s, e), rest = idx.slice(0, s).concat(idx.slice(e));
  const q = p >= e ? p - (e - s) : p;
  const order = rest.slice(0, q).concat(blk, rest.slice(q));
  return { lines: order.map(k => lines[k]), order };
}
function ckToggleMove(lines, idx) {   // nach dem Abhaken oder Öffnen: unter die offenen Geschwister, samt Unterpunkten
  const r = ckSibs(lines, idx), me = r.sibs.find(x => x.s === idx); if (!me) return null;
  const open = r.sibs.filter(x => x !== me && !x.done);
  const p = open.length ? open[open.length - 1].e : r.s;
  if (p === me.s || p === me.e) return null;
  return ckMoveBlock(lines, me.s, me.e, p);
}
/* Alter Platz eines abgehakten Punktes. Die Notiz merkt sich (verschlüsselt im Feld ck) die natürliche Reihenfolge
   ihrer Listenpunkte. Abhaken ändert sie nicht, Verschieben oder Bearbeiten der offenen Punkte schon. Wird ein Haken
   entfernt, kommt der Punkt vor den nächsten offenen Punkt dieser Reihenfolge. So steht die Liste, sobald alle Haken
   weg sind, wieder genau wie vorher, egal in welcher Reihenfolge abgehakt und geöffnet wurde. */
const ckKey = l => ckLevel(l) + "|" + l.replace(/^\s*\[( |x|X)\] ?/, "").trim();
function ckKeysOf(lines) { return lines.map(l => (ckIs(l) ? ckKey(l) : null)); }   // gleiche Punkte teilen sich ihre Plätze
function ckRuns(lines) {   // alle Geschwisterläufe (je Liste und Stufe)
  const runs = [], seen = new Set();
  for (let i = 0; i < lines.length; i++) {
    if (!ckIs(lines[i])) continue;
    const r = ckSibs(lines, i), id = r.s + ":" + ckLevel(lines[i]);
    if (!seen.has(id)) { seen.add(id); runs.push(r.sibs); }
  }
  return runs;
}
function ckClaim(o, keys, used) {   // jedem Schlüssel einen freien Platz in o geben, möglichst hinter dem des Vorgängers
  let last = -1;
  return keys.map(k => {
    let hit = -1;
    for (let i = last + 1; i < o.length && hit < 0; i++) if (o[i] === k && !used.has(i)) hit = i;
    for (let i = 0; i < o.length && hit < 0; i++) if (o[i] === k && !used.has(i)) hit = i;
    if (hit >= 0) { used.add(hit); last = hit; }
    return hit;
  });
}
function ckSync(n, lines) {   // gemerkte Reihenfolge an den Text anpassen
  const keyAt = ckKeysOf(lines), count = {};
  keyAt.forEach(k => { if (k) count[k] = (count[k] || 0) + 1; });
  if (!Object.keys(count).length) { delete n.ck; return; }
  const left = Object.assign({}, count), o = [];
  for (const k of (n.ck && Array.isArray(n.ck.o) ? n.ck.o : [])) if (left[k] > 0) { o.push(k); left[k]--; }   // Weggefallenes raus
  const seen = {}; let prev = -1;
  keyAt.forEach(k => {   // neue Punkte hinter ihren Vorgänger im Text
    if (!k) return;
    seen[k] = (seen[k] || 0) + 1;
    const have = o.filter(x => x === k).length;
    if (seen[k] > have) { o.splice(prev + 1, 0, k); prev = prev + 1; }
    else { let c = 0; for (let i = 0; i < o.length; i++) if (o[i] === k && ++c === seen[k]) { prev = Math.max(prev, i); break; } }
  });
  const used = new Set();
  for (const sibs of ckRuns(lines)) {   // offene Punkte: Reihenfolge wie im Text, ihre Plätze werden der Reihe nach neu belegt
    const open = sibs.filter(x => !x.done).map(x => keyAt[x.s]);
    const pos = ckClaim(o, open, used).filter(p => p >= 0).sort((x, y) => x - y);
    pos.forEach((p, j) => { o[p] = open[j]; });
  }
  n.ck = { o: o.slice(0, 400) };
}
function ckReturnMove(lines, idx, o) {   // Zeile idx ist schon geöffnet: vor den nächsten offenen Punkt der Reihenfolge
  if (!Array.isArray(o)) return ckToggleMove(lines, idx);
  const keyAt = ckKeysOf(lines), r = ckSibs(lines, idx), me = r.sibs.find(x => x.s === idx); if (!me) return null;
  const open = r.sibs.filter(x => x !== me && !x.done), used = new Set();
  const opos = ckClaim(o, open.map(x => keyAt[x.s]), used), mp = ckClaim(o, [keyAt[idx]], used)[0];
  if (mp < 0) return ckToggleMove(lines, idx);
  let p = null;
  for (let j = 0; j < open.length; j++) if (opos[j] > mp) { p = open[j].s; break; }
  if (p === null) { let b = null; for (let j = 0; j < open.length; j++) if (opos[j] >= 0 && opos[j] < mp) b = open[j]; p = b ? b.e : r.s; }
  if (p === me.s || p === me.e) return null;
  return ckMoveBlock(lines, me.s, me.e, p);
}
function ckUncheckAll(lines, n) {   // alle Haken weg, zurück in die gemerkte Reihenfolge
  lines = lines.slice();
  const done = () => lines.map((l, i) => (ckIs(l) && ckDone(l) ? i : -1)).filter(i => i >= 0);
  const open1 = i => { lines[i] = lines[i].replace(/\[(x|X)\]/, "[ ]"); };
  const memo = { ck: n && n.ck ? n.ck : null };
  ckSync(memo, lines);
  const o = memo.ck && memo.ck.o;
  // von oben nach unten öffnen: ohne gemerkte Reihenfolge behalten sie so ihre Reihenfolge unter den offenen Punkten
  for (let d = done(); d.length; d = done()) { const i = d[0]; open1(i); const mv = ckReturnMove(lines, i, o); if (mv) lines = mv.lines; }
  return lines;
}
const ckHasDone = text => text.split("\n").some(l => ckIs(l) && ckDone(l));
const ckHasOpen = text => text.split("\n").some(l => ckIs(l) && !ckDone(l));
const ckCheckAll = lines => lines.map(l => (ckIs(l) && !ckDone(l) ? l.replace(/\[ \]/, "[x]") : l));   // Reihenfolge bleibt, die gemerkte auch
function ckSortRun(lines, s, e) {
  const items = [];
  for (let i = s; i < e;) { const j = Math.min(e, ckEnd(lines, i)); items.push({ head: lines[i], kids: ckSortRun(lines, i + 1, j), done: ckDone(lines[i]) }); i = j; }
  return items.filter(x => !x.done).concat(items.filter(x => x.done)).flatMap(x => [x.head].concat(x.kids));
}
function ckDropRun(lines, s, e) {   // erledigte Punkte weg; offene Unterpunkte eines erledigten Punktes bleiben, eine Stufe höher
  const out = [];
  for (let i = s; i < e;) { const j = Math.min(e, ckEnd(lines, i)); const kids = ckDropRun(lines, i + 1, j);
    if (ckDone(lines[i])) kids.forEach(k => out.push(ckOut1(k))); else { out.push(lines[i]); kids.forEach(k => out.push(k)); }
    i = j; }
  return out;
}
function ckMap(lines, fn) {   // fn auf jeden zusammenhängenden Checklistenblock
  const out = [];
  for (let i = 0; i < lines.length;) { if (!ckIs(lines[i])) { out.push(lines[i++]); continue; } let j = i; while (j < lines.length && ckIs(lines[j])) j++; fn(lines, i, j).forEach(x => out.push(x)); i = j; }
  return out;
}
const ckSortDone = lines => ckMap(lines, ckSortRun);
const ckNeedsSort = text => { const l = text.split("\n"); return ckSortDone(l).join("\n") !== l.join("\n"); };
const ckDropDone = lines => ckMap(lines, ckDropRun);
function ckShift(lines, a, b, dir) {   // Zeilen a..b samt Unterpunkten um eine Stufe ein- oder ausrücken
  const pick = new Set();
  for (let i = a; i <= b; i++) if (ckIs(lines[i])) for (let k = i; k < ckEnd(lines, i); k++) pick.add(k);
  if (!pick.size) return null;
  const top = Math.min(...pick);
  if (dir > 0) { if (top === 0 || !ckIs(lines[top - 1]) || ckLevel(lines[top - 1]) < ckLevel(lines[top])) return null; }
  else if (ckLevel(lines[top]) === 0) return null;
  const out = lines.slice();
  for (const k of pick) { if (dir > 0) { if (ckLevel(out[k]) >= CK_MAXL) return null; out[k] = "  " + out[k]; } else out[k] = ckOut1(out[k]); }
  return { lines: out, caret: a };
}
function ckStep(lines, i, dir) {   // Punkt samt Unterpunkten über oder unter den Nachbarn auf gleicher Stufe schieben
  if (!ckIs(lines[i])) return null;
  const r = ckSibs(lines, i), k = r.sibs.findIndex(x => x.s === i); if (k < 0) return null;
  const t = k + dir; if (t < 0 || t >= r.sibs.length) return null;
  const me = r.sibs[k], other = r.sibs[t];
  const res = dir < 0 ? ckMoveBlock(lines, me.s, me.e, other.s) : ckMoveBlock(lines, me.s, me.e, other.e);
  return { lines: res.lines, caret: res.order.indexOf(me.s) };
}
function advMode() { try { return localStorage.getItem("chiffre.mode") !== "simple"; } catch (e) { return true; } }   // bestehende Installationen (ohne Eintrag) behalten alles; neue Tresore starten "Einfach"
function refreshAdvNote() {
  const a = advMode(), n = $("advNote"), t = $("advToggle"), s = $("modeSimple"), d = $("modeAdv");
  if (t) t.checked = a;
  if (s) s.setAttribute("aria-pressed", String(!a));   // Umschaltknöpfe (seit 1.45.91; vorher eine Optionsgruppe, die Pfeiltasten erwarten ließ)
  if (d) d.setAttribute("aria-pressed", String(a));
  try { refreshNoLockUI(); refreshBackupInfo(); refreshAdvActive(); } catch (e) {}
  if (n) n.textContent = a ? tr("Erweitert ist an. Zurück zu Einfach geht hier jederzeit, ohne Rückfrage.") : tr("Zeigt zusätzliche Funktionen, etwa die Suche in einer Notiz, Verweise und das Sperren einzelner Notizen.");
}
/* Rückfrage vor Erweitert: ein Fenster von unten wie die anderen Fenster in Chiffre, ruhig, ohne Warnfarbe */
function askAdvanced() {
  openActions(tr("Erweitert einschalten?"), [], () => h("div", { class: "act-body adv-ask" },
    h("h3", null, svgIcon("info"), h("span", null, tr("Erweitert einschalten?"))),
    h("p", null, tr("Erweitert zeigt zusätzliche Werkzeuge, etwa die Suche in einer Notiz, Verweise zwischen Notizen und das Sperren einzelner Notizen.")),
    h("p", { class: "sublabel" }, tr("Die Menüs werden dadurch etwas voller. Du kannst jederzeit hier in den Einstellungen zu Einfach zurückkehren.")),
    h("div", { class: "adv-btns" },
      h("button", { class: "btn", type: "button", id: "advAskNo", onclick: () => closeActions() }, tr("Abbrechen")),
      h("button", { class: "btn primary", type: "button", id: "advAskOk", onclick: () => { closeActions(); setAdvMode("advanced"); refreshAdvNote(); } }, tr("Einschalten")))));
  if (actEl) actEl.querySelectorAll(".act-done, .act-title").forEach(e => e.remove());   // eigene Überschrift und eigene Knöpfe statt „Fertig“
}
function setAdvMode(m) { try { localStorage.setItem("chiffre.mode", m === "simple" ? "simple" : "advanced"); } catch (e) {} refreshThemeButtons(); try { refreshMore(); } catch (e) {} try { refreshBackupDir(); } catch (e) {} try { refreshBio(); } catch (e) {} try { refreshGroups(); } catch (e) {} try { refreshMorning(); } catch (e) {} try { refreshSetSums(); } catch (e) {} }
// Erledigte Punkte kommen immer nach unten (bis 1.46 wählbar mit „Stehen lassen“; die alte Einstellung wird beim Start entfernt)
try { localStorage.removeItem("chiffre.cksort"); localStorage.removeItem("chiffre.tagsym"); } catch (e) {}   // abgeschaffte Einstellungen: „Erledigte Punkte“, Symbole für Etiketten (seit 1.47.0)
function ckCaret(ta) {
  const v = ta.value, p = ta.selectionStart, a = v.slice(0, p).split("\n").length - 1;
  return { lines: v.split("\n"), a, b: v.slice(0, ta.selectionEnd).split("\n").length - 1, col: p - (p === 0 ? 0 : v.lastIndexOf("\n", p - 1) + 1) };
}
function ckCaretOnItem(ta) { const c = ckCaret(ta); return ckIs(c.lines[c.a] || ""); }
function ckEdit(ta, op) {
  const c = ckCaret(ta);
  const r = op === "in" ? ckShift(c.lines, c.a, c.b, 1) : op === "out" ? ckShift(c.lines, c.a, c.b, -1) : ckStep(c.lines, c.a, op === "up" ? -1 : 1);
  if (!r) return false;
  ta.value = r.lines.join("\n");
  let off = 0; for (let k = 0; k < r.caret; k++) off += r.lines[k].length + 1;
  const col = Math.max(0, Math.min(r.lines[r.caret].length, c.col + (op === "in" ? 2 : op === "out" ? -2 : 0)));
  ta.setSelectionRange(off + col, off + col);
  ta.dispatchEvent(new Event("input")); ta.focus();
  return true;
}
function ckTextOp(ta, fn) {
  const before = ta.value; ta.value = fn(before.split("\n")).join("\n");
  if (ta.value !== before) { ta.dispatchEvent(new Event("input")); ta.focus(); }
}
async function ckBulkNote(id, all) {   // "Alle abhaken" (all) oder "Alle Haken entfernen" auf der gespeicherten Notiz, mit Rückgängig
  const n = notes.find(x => x.id === id); if (!n) return;
  const old = n.text; ckSync(n, old.split("\n"));
  const oldCk = n.ck ? JSON.parse(JSON.stringify(n.ck)) : null;
  const next = (all ? ckCheckAll(old.split("\n")) : ckUncheckAll(old.split("\n"), n)).join("\n");
  if (next === old) { toast("Nichts zu ändern."); return; }
  n.text = next; ckSync(n, next.split("\n"));
  try { await persist(); } catch (e) { n.text = old; if (oldCk) n.ck = oldCk; else delete n.ck; toast("Speichern fehlgeschlagen."); return; }
  haptic(all ? "confirm" : "tick"); render();
  toastUndo(tr(all ? "Alle abgehakt" : "Alle Haken entfernt"), async () => { const m = notes.find(x => x.id === id); if (!m) return; const mw = noteCopy(m); m.text = old; if (oldCk) m.ck = oldCk; else delete m.ck; try { await persist(); } catch (e) { noteBack(m, mw); render(); toast("Speichern fehlgeschlagen."); return; } render(); });
}
const ckUncheckNote = id => ckBulkNote(id, false);
async function ckNoteOp(id, fn, msg) {   // auf den gespeicherten Text einer Notiz (Leseansicht)
  const n = notes.find(x => x.id === id); if (!n) return;
  const old = n.text, next = fn(old.split("\n")).join("\n");
  if (next === old) { toast("Nichts zu ändern."); return; }
  n.text = next;
  try { await persist(); } catch (e) { n.text = old; toast("Speichern fehlgeschlagen."); return; }
  render();
  toastUndo(tr(msg), async () => { const m = notes.find(x => x.id === id); if (!m) return; const mw = noteCopy(m); m.text = old; try { await persist(); } catch (e) { noteBack(m, mw); render(); toast("Speichern fehlgeschlagen."); return; } render(); });
}
function ckTools(ta) {   // Leiste über der unteren Leiste: erscheint, wenn der Cursor in einem Checklistenpunkt steht
  const mkb = (icon, label, op) => h("button", { class: "btn icon", type: "button", "aria-label": tr(label), onpointerdown: e => e.preventDefault(), onmousedown: e => e.preventDefault(), onclick: () => ckEdit(ta, op) }, svgIcon(icon));
  const wrap = h("div", { class: "ck-tools" }, mkb("arrowl", "Punkt ausrücken", "out"), mkb("arrowr", "Punkt einrücken", "in"), mkb("arrowu", "Punkt nach oben", "up"), mkb("arrowd", "Punkt nach unten", "down"));
  ta._ckTools = wrap;
  if (!ta._ckBound) {
    ta._ckBound = true;
    const upd = () => { const w = ta._ckTools; if (w) w.classList.toggle("on", advMode() && document.activeElement === ta && ckCaretOnItem(ta)); };
    ["keyup", "click", "input", "focus", "blur"].forEach(ev => ta.addEventListener(ev, () => setTimeout(upd, 0)));
    const sel = () => { if (!ta.isConnected && ta._ckSeen) { document.removeEventListener("selectionchange", sel); return; } if (ta.isConnected) ta._ckSeen = true; if (document.activeElement === ta) upd(); };
    document.addEventListener("selectionchange", sel);
  }
  return wrap;
}
/* Suche in der Notiz (Erweitert): Leiste unter der Kopfzeile, Treffer im Lesen markiert, im Bearbeiten ausgewählt */
function findMatches(hay, q) {
  const out = []; if (!q) return out;
  const h0 = hay.toLowerCase(), s0 = q.toLowerCase(); let i = 0;
  while ((i = h0.indexOf(s0, i)) !== -1) { out.push(i); i += s0.length; }
  return out;
}
function taCharY(ta, idx) {   // senkrechte Lage eines Zeichens im Textfeld (Spiegel-Element gleicher Schrift)
  const cs = getComputedStyle(ta), d = document.createElement("div");
  ["fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "wordSpacing", "textTransform", "tabSize", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "borderTopWidth", "borderRightWidth", "borderBottomWidth", "borderLeftWidth", "boxSizing"].forEach(k => { d.style[k] = cs[k]; });
  Object.assign(d.style, { position: "absolute", visibility: "hidden", whiteSpace: "pre-wrap", overflowWrap: "break-word", top: "0", left: "-9999px", width: ta.getBoundingClientRect().width + "px" });
  d.textContent = ta.value.slice(0, idx);
  const m = document.createElement("span"); m.textContent = "​"; d.append(m);
  document.body.append(d); const y = m.offsetTop; d.remove();
  return y;
}
function openNoteFind(li, ta) {
  if (!li || !li.isConnected) return;
  let bar = li.querySelector(".note-find");
  if (bar) { const i0 = bar.querySelector("input"); if (i0) i0.focus(); return; }
  const inp = h("input", { type: "search", class: "nf-in", placeholder: tr("In Notiz suchen"), "aria-label": tr("In Notiz suchen"), autocomplete: "off", autocapitalize: "off", spellcheck: "false", enterkeyhint: "search" });
  const cnt = h("span", { class: "nf-cnt", "aria-live": "polite" });
  let cur = -1, list = [];
  const clearMarks = () => li.querySelectorAll("mark.fh").forEach(m => { const par = m.parentNode; par.replaceChild(document.createTextNode(m.textContent), m); par.normalize(); });
  const showCount = () => {
    const q = inp.value;
    cnt.textContent = !q ? "" : !list.length ? tr("Keine Treffer.") : cur >= 0 ? (cur + 1) + " / " + list.length : (list.length === 1 ? tr("1 Treffer") : tr("{n} Treffer", { n: list.length }));
  };
  const scrollTo = y => { try { li.scrollTo({ top: Math.max(0, y), behavior: reducedMotion() ? "auto" : "smooth" }); } catch (e) { li.scrollTop = Math.max(0, y); } };
  const markAll = q => {   // Lesen: Treffer in den Textstellen der Notiz hervorheben
    clearMarks(); if (!q) return [];
    const nodes = [];
    li.querySelectorAll(".note-main .note-text").forEach(el => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let t; while ((t = w.nextNode())) nodes.push(t); });
    const lq = q.toLowerCase();
    nodes.forEach(t => {
      const idx = findMatches(t.data, q); if (!idx.length) return;
      const frag = document.createDocumentFragment(); let pos = 0;
      idx.forEach(i => { if (i > pos) frag.append(t.data.slice(pos, i)); const m = document.createElement("mark"); m.className = "fh"; m.textContent = t.data.slice(i, i + lq.length); frag.append(m); pos = i + lq.length; });
      if (pos < t.data.length) frag.append(t.data.slice(pos));
      t.replaceWith(frag);
    });
    return Array.from(li.querySelectorAll("mark.fh"));
  };
  const go = i => {
    if (!list.length) { showCount(); return; }
    cur = (i + list.length) % list.length;
    if (ta) {
      const q = inp.value, st = list[cur];
      try { ta.focus({ preventScroll: true }); ta.setSelectionRange(st, st + q.length); } catch (e) {}
      const y = ta.getBoundingClientRect().top - li.getBoundingClientRect().top + taCharY(ta, st);
      scrollTo(li.scrollTop + y - li.clientHeight * 0.35);
    } else {
      list.forEach((m, k) => m.classList.toggle("cur", k === cur));
      const m = list[cur], y = m.getBoundingClientRect().top - li.getBoundingClientRect().top;
      scrollTo(li.scrollTop + y - li.clientHeight * 0.35);
    }
    showCount();
  };
  const recompute = jump => {
    const q = inp.value; cur = -1;
    list = ta ? findMatches(ta.value, q) : markAll(q);
    showCount();
    if (jump && !ta && list.length) go(0);
  };
  const refreshList = () => { if (ta) { list = findMatches(ta.value, inp.value); if (cur >= list.length) cur = list.length - 1; } };   // Bearbeiten: Text kann sich geändert haben, die Position bleibt
  const keep = e => e.preventDefault();
  const mk = (icon, label, fn) => h("button", { class: "btn icon", type: "button", "aria-label": tr(label), onpointerdown: keep, onmousedown: keep, onclick: fn }, svgIcon(icon));
  const close = () => { clearMarks(); bar.remove(); };
  inp.addEventListener("input", () => recompute(true));
  inp.addEventListener("keydown", e => {
    if (e.key === "Enter") { e.preventDefault(); refreshList(); go(e.shiftKey ? cur - 1 : cur + 1); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
  });
  bar = h("div", { class: "note-find" }, inp, cnt,
    mk("arrowu", "Vorheriger Treffer", () => { refreshList(); go(cur < 0 ? list.length - 1 : cur - 1); }),
    mk("arrowd", "Nächster Treffer", () => { refreshList(); go(cur + 1); }),
    mk("close", "Suche schließen", close));
  const head = li.querySelector(".note-head");
  if (head) head.after(bar); else li.prepend(bar);
  setTimeout(() => { try { inp.focus(); } catch (e) {} }, 0);
}
function checklistNode(n, isOpen) {
  const lines = n.text.split("\n");
  const rows = [];
  lines.forEach((line, i) => {
    const m = /^\s*\[( |x|X)\] ?(.*)$/.exec(line);
    if (m) {
      const done = m[1] !== " ";
      let row = null;
      const go = e => { e.stopPropagation(); toggleCheck(n.id, i, row); };
      // Nur das Kästchen hakt ab. Ein Tipp auf den Text öffnet die Notiz zum Lesen, langes Drücken zum Bearbeiten.
      const lvl = ckLevel(line);
      rows.push({ i, el: row = h("span", { class: "ck" + (done ? " done" : ""), "data-i": String(i), style: lvl ? "margin-left:" + lvl * 22 + "px" : null },
        h("span", { class: "box", role: "checkbox", "aria-checked": String(done), "aria-label": m[2], tabindex: "0", onclick: go,
          onkeydown: e => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); go(e); } } }),
        h("span", { class: "ckt" }, m[2])) });
    } else if (HEAD_LINE.test(line)) rows.push({ i, el: h("span", { class: "ckh" }, HEAD_LINE.exec(line)[1]) });
    else if (line.trim()) {   // Text zwischen den Listen: aufeinanderfolgende Zeilen bilden einen Absatz
      const last = rows[rows.length - 1];
      if (last && last.para) last.el.textContent += "\n" + line;
      else rows.push({ i, para: true, el: h("span", { class: "ckp" }, line) });
    } else if (rows.length && !rows[rows.length - 1].gap) rows.push({ i, gap: true, el: h("span", { class: "ckgap" }) });   // Leerzeile: Abstand
  });
  while (rows.length && rows[rows.length - 1].gap) rows.pop();
  // Vorschau: höchstens 6 Zeilen mit Inhalt (Abstände zählen nicht)
  let cap = rows.length;
  if (!isOpen) { let c = 0; cap = rows.findIndex(r => !r.gap && ++c > 6); if (cap < 0) cap = rows.length; while (cap > 0 && rows[cap - 1].gap) cap--; }
  const kids = rows.slice(0, cap).map(r => r.el), rest = rows.slice(cap).filter(r => !r.gap).length;
  if (rest) kids.push(h("span", { class: "ck-more" }, tr("… und {n} weitere", { n: rest })));
  return h("span", { class: "note-text ck-list" }, kids);
}
async function toggleCheck(id, idx, row) {
  const n = notes.find(x => x.id === id); if (!n) return;
  const old = n.text, was = noteCopy(n);
  let lines = old.split("\n");
  let nowDone = false;
  lines[idx] = lines[idx].replace(/\[( |x|X)\]/, (m, c) => { nowDone = c === " "; return nowDone ? "[x]" : "[ ]"; });
  haptic(nowDone ? "confirm" : "tick");
  ckSync(n, old.split("\n"));   // gemerkte Reihenfolge auf den Stand vor dem Tippen bringen
  let mv = null;
  // Erledigtes rutscht unter die offenen Punkte, Geöffnetes kehrt an seinen alten Platz zurück
  mv = nowDone ? ckToggleMove(lines, idx) : ckReturnMove(lines, idx, n.ck && n.ck.o);
  if (mv) lines = mv.lines;
  n.text = lines.join("\n");
  ckSync(n, lines);
  const ta = $("edit-" + id), tIn = $("title-" + id), taWas = ta ? ta.value : null;
  const taSet = !!ta && joinTitle(tIn ? tIn.value : "", ta.value).trim() === old.trim();
  const taNew = taSet ? splitTitle(n.text).body : null;
  if (taSet) ta.value = taNew;
  const listEl = row && row.isConnected ? row.closest(".ck-list") : null;
  if (mv && listEl) {
    // Nur die Liste neu aufbauen, die Punkte gleiten an ihren neuen Platz
    const tops = new Map(); listEl.querySelectorAll(".ck[data-i]").forEach(r => tops.set(+r.dataset.i, r.getBoundingClientRect().top));
    const fresh = readId === n.id ? inlineLinks(checklistNode(n, !!listEl.closest("li.note.open")), n) : checklistNode(n, !!listEl.closest("li.note.open"));
    listEl.replaceWith(fresh);
    if (!reducedMotion()) fresh.querySelectorAll(".ck[data-i]").forEach(r => {
      const was = tops.get(mv.order[+r.dataset.i]); if (was === undefined) return;
      const dy = was - r.getBoundingClientRect().top;
      if (Math.abs(dy) > 1 && r.animate) r.animate([{ transform: "translateY(" + dy + "px)" }, { transform: "none" }], { duration: 260, easing: EASE });
    });
  } else if (row && row.isConnected) {
    // Nur dieses Kästchen ändern, ohne die Liste neu zu bauen: so springt nichts
    row.classList.toggle("done", nowDone);
    const box = row.querySelector(".box"); if (box) box.setAttribute("aria-checked", String(nowDone));
  } else render();
  try { await persist(); }
  catch (e) {   // nicht abgelegt (seit 1.45.93): der Haken geht zurück, sonst stünde etwas da, das nach dem Neustart fehlt
    noteBack(n, was); if (taSet && ta.isConnected && ta.value === taNew) ta.value = taWas;
    render(); toast("Speichern fehlgeschlagen.");
  }
}
/* Checklisten-Knopf: wirkt auf die markierten Zeilen, sonst auf den Absatz am Cursor (Zeilen bis zur nächsten
   Leerzeile). So lässt sich mitten im Text eine Liste beginnen; auf einer leeren Zeile entsteht ein neuer Punkt. */
function toggleChecklistText(ta) {
  const v = ta.value, lines = v.split("\n");
  const lineAt = pos => v.slice(0, pos).split("\n").length - 1;
  const s0 = ta.selectionStart ?? v.length, e0 = ta.selectionEnd ?? s0;
  let a = lineAt(s0), b = lineAt(e0 > s0 && v[e0 - 1] === "\n" ? e0 - 1 : e0);
  if (s0 === e0 && lines[a].trim()) {   // ohne Auswahl: der ganze Absatz
    while (a > 0 && lines[a - 1].trim()) a--;
    while (b < lines.length - 1 && lines[b + 1].trim()) b++;
  }
  const idx = []; for (let i = a; i <= b; i++) if (lines[i].trim() && !HEAD_LINE.test(lines[i])) idx.push(i);
  let caretLine = b;
  if (!idx.length) {   // leere Zeile: hier einen Punkt beginnen
    lines[a] = lines[a].replace(/^(\s*).*$/, "$1[ ] "); caretLine = a;
  } else {
    const all = idx.every(i => CK_LINE.test(lines[i]));
    for (const i of idx) lines[i] = all ? lines[i].replace(/^(\s*)\[( |x|X)\] ?/, "$1") : CK_LINE.test(lines[i]) ? lines[i] : lines[i].replace(/^(\s*)/, "$1[ ] ");
  }
  ta.value = lines.join("\n");
  const pos = lines.slice(0, caretLine + 1).join("\n").length;
  ta.dispatchEvent(new Event("input")); ta.focus();
  ta.setSelectionRange(pos, pos);
}
function bindChecklistKeys(ta) {
  ta._ckPrev = ta.value;
  const remember = () => { ta._ckPrev = ta.value; };
  ta.addEventListener("focus", remember);
  ta.addEventListener("keydown", e => {
    if (e.key === "Enter" || e.keyCode === 229 || e.key === "Unidentified") diag("liste taste", (e.key || "-") + "/" + e.keyCode + (e.isComposing ? " wort" : ""));
    remember();
    if (e.isComposing) return;
    if (e.key === "Tab" && !e.ctrlKey && !e.metaKey && !e.altKey) {   // Tab rückt Unterpunkte ein, Umschalt+Tab aus
      if (ckCaretOnItem(ta)) { e.preventDefault(); ckEdit(ta, e.shiftKey ? "out" : "in"); }
      return;
    }
    if (e.key !== "Enter" || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    if (ckEnter(ta)) { e.preventDefault(); remember(); ta._ckDone = performance.now(); }
  });
  /* Android-Tastaturen melden Enter oft nicht als Taste (keyCode 229), etwa wenn sie gerade ein Wort bearbeiten,
     z. B. nach dem erneuten Öffnen einer Notiz. Dann kommt nur der Zeilenumbruch als Eingabe: den hier abfangen. */
  ta.addEventListener("beforeinput", e => {
    if (e.inputType === "insertLineBreak" || e.inputType === "insertParagraph" || (e.data && e.data.includes("\n"))) diag("liste umbruch", e.inputType + (e.cancelable ? "" : " fest"));
    if (e.inputType !== "insertLineBreak" && e.inputType !== "insertParagraph") return;
    // schon über die Taste erledigt, die Tastatur schickt den Umbruch trotzdem hinterher: nicht doppelt
    if (ta._ckDone && performance.now() - ta._ckDone < 150) { if (e.cancelable) e.preventDefault(); ta._ckDone = 0; return; }
    if (e.cancelable && ckEnter(ta)) { e.preventDefault(); remember(); }
  });
  /* Letztes Netz, egal wie die Tastatur den Umbruch schickt (als Taste, als Umbruch oder als Text):
     wurde gerade genau ein Zeilenumbruch hinter einem Checklistenpunkt eingefügt, den nächsten Punkt ergänzen. */
  ta.addEventListener("input", e => {
    const prev = ta._ckPrev, v = ta.value, pos = ta.selectionStart;
    ta._ckPrev = v;
    if (!e.isTrusted || prev == null || pos !== ta.selectionEnd || v.length !== prev.length + 1 || v[pos - 1] !== "\n") return;
    if (v.slice(0, pos - 1) + v.slice(pos) !== prev) return;   // nicht genau ein eingefügter Umbruch
    if (ta._ckDone && performance.now() - ta._ckDone < 150) { ta._ckDone = 0; ta.setRangeText("", pos - 1, pos, "end"); remember(); return; }   // doppelter Umbruch der Tastatur: wieder weg
    const ls = v.lastIndexOf("\n", pos - 2) + 1;
    const m = CK_ITEM.exec(v.slice(ls, pos - 1));
    diag("liste netz", m ? "punkt" : "kein punkt " + ckShape(v.slice(ls, pos - 1)));
    if (!m) return;
    if ((m[3] || "").trim() === "") ta.setRangeText(ckLevel(m[0]) > 0 ? ckOut1(m[1]) + "[ ] " : "", ls, pos, "end");   // leerer Punkt: eine Stufe zurück bzw. Liste beenden
    else ta.setRangeText(m[1] + "[ ] ", pos, pos, "end");
    remember();
    ta.dispatchEvent(new Event("input"));
  });
}
function ckShape(t) {   // Form einer Zeile fürs Diagnoseprotokoll, ohne Inhalt: Buchstaben und Ziffern werden zu "a"
  return Array.from(t.slice(0, 14), ch => /[\p{L}\p{N}]/u.test(ch) ? "a" : ch === " " ? "_" : ch === "\t" ? "t" : /[\x21-\x7e]/.test(ch) ? ch : "<" + ch.codePointAt(0).toString(16) + ">").join("") + (t.length > 14 ? "…" : "");
}
function ckEnter(ta) {   // Enter in einem Checklistenpunkt: nächster Punkt auf derselben Stufe; true = erledigt
  const pos = ta.selectionStart;
  if (pos !== ta.selectionEnd) { diag("liste auswahl", pos + "-" + ta.selectionEnd + "/" + ta.value.length); return false; }
  const ls = ta.value.lastIndexOf("\n", pos - 1) + 1;
  const m = CK_ITEM.exec(ta.value.slice(ls, pos));
  if (!m) { diag("liste zeile", pos + "/" + ta.value.length + " " + ckShape(ta.value.slice(ls, pos)) + " | danach " + ckShape(ta.value.slice(pos, pos + 6))); return false; }
  if ((m[3] || "").trim() === "") ta.setRangeText(ckLevel(m[0]) > 0 ? ckOut1(m[1]) + "[ ] " : "", ls, pos, "end");   // leere Zeile: eine Stufe zurück, auf oberster Stufe beendet sie die Liste
  else ta.setRangeText("\n" + m[1] + "[ ] ", pos, pos, "end");
  ta.dispatchEvent(new Event("input"));
  return true;
}

/* Etiketten: #Stichwort im Text, Filter nur im Arbeitsspeicher */
const TAG_RE = /(^|[\s(])#([\p{L}\p{N}_-]{1,30})/gu;
let tagQ = "";
function tagsOf(text) { const s = new Set(); for (const m of text.matchAll(TAG_RE)) s.add(m[2].toLowerCase()); return [...s]; }
function refreshTags() {
  const count = new Map();
  for (const n of notes) for (const t of tagsOf(n.text)) count.set(t, (count.get(t) || 0) + 1);
  if (tagQ && !count.has(tagQ)) tagQ = "";
  const top = [...count.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "de")).slice(0, 12).map(x => x[0]);
  if (tagQ && !top.includes(tagQ)) top.push(tagQ);
  $("tagRow").hidden = top.length === 0;
  if (!$("tagRow")._fade) { $("tagRow")._fade = 1; $("tagRow").addEventListener("scroll", tagFade, { passive: true }); window.addEventListener("resize", () => requestAnimationFrame(tagFade)); }
  $("tagRow").replaceChildren(
    h("button", { class: "chip", type: "button", id: "tagAll", "aria-pressed": String(!tagQ), onclick: () => { tagQ = ""; render(); } }, tr("Alle")),
    ...top.map(t => h("button", { class: "chip", type: "button", "aria-pressed": String(t === tagQ),
      onclick: () => { tagQ = tagQ === t ? "" : t; render(); } }, "#" + t)));
  requestAnimationFrame(tagFade);
}
function tagFade() {   // Blende links/rechts nur, wo noch Schlagwörter verdeckt sind
  const r = $("tagRow"); if (!r || r.hidden) return;
  const max = r.scrollWidth - r.clientWidth;
  r.classList.toggle("fade-l", r.scrollLeft > 2);
  r.classList.toggle("fade-r", r.scrollLeft < max - 2);
}

/* Etiketten verwalten (seit 1.47.0, an der Stelle der Symbole): ein Etikett in allen Notizen umbenennen oder entfernen.
   Ein Etikett gibt es nur, weil es in einer Notiz steht; „hinzufügen“ heißt weiter: #wort in eine Notiz schreiben.
   Groß und klein zählen gleich (#Arzt = #arzt), #arztpraxis bleibt unberührt. Steht der neue Name schon in der Notiz,
   fällt der alte weg (zusammengelegt, nie doppelt). Das Bearbeitungsdatum bleibt, damit nichts in der Liste springt. */
const TAG_NAME = /^[\p{L}\p{N}_-]{1,30}$/u;
function tagCounts() {
  const count = new Map();
  for (const n of notes) for (const t of tagsOf(n.text)) count.set(t, (count.get(t) || 0) + 1);
  return [...count.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], locale()));
}
function tagEdit(text, old, rep) {   // rep: neuer Name, null = entfernen; gibt den neuen Text zurück
  const has = rep !== null && tagsOf(text).includes(rep.toLowerCase()) && rep.toLowerCase() !== old;
  const drop = rep === null || has;
  let out = "", at = 0;
  for (const m of text.matchAll(TAG_RE)) {
    if (m[2].toLowerCase() !== old) continue;
    const pre = m[1], s = m.index + pre.length, e = s + 1 + m[2].length;
    if (!drop) { out += text.slice(at, s) + "#" + rep; at = e; continue; }
    // entfernen: ein Leerzeichen davor (oder, am Zeilenanfang, danach) geht mit, damit keine Lücke bleibt
    if (pre === " " || pre === "\t") { out += text.slice(at, s - 1); at = e; }
    else { out += text.slice(at, s); at = e + (text[e] === " " ? 1 : 0); }
  }
  out += text.slice(at);
  if (!drop) return out;
  // Zeilen, in denen nur das Etikett stand, fallen ganz weg (statt als Leerzeile zu bleiben); die Zeilenzahl ist bis hier gleich
  const was = text.split("\n");
  return out.split("\n").filter((l, i) => l.trim() || !was[i].trim()).join("\n");
}
async function tagApply(old, rep) {   // true = geändert
  const hit = notes.filter(n => tagsOf(n.text).includes(old));
  if (!hit.length) return false;
  const was = hit.map(n => [n, noteCopy(n)]);
  for (const n of hit) { n.text = tagEdit(n.text, old, rep); ckSync(n, n.text.split("\n")); }
  if (tagQ === old) tagQ = rep === null ? "" : rep.toLowerCase();
  try { await persist(); } catch (e) { for (const [n, c] of was) noteBack(n, c); render(); toast("Speichern fehlgeschlagen."); return false; }
  render();
  const after = hit.map(n => [n.id, n.text]);
  const msg = rep === null ? tr(hit.length === 1 ? "#{t} aus 1 Notiz entfernt" : "#{t} aus {n} Notizen entfernt", { t: old, n: hit.length })
    : tr(hit.length === 1 ? "#{t} in 1 Notiz umbenannt" : "#{t} in {n} Notizen umbenannt", { t: old, n: hit.length });
  toastUndo(msg, async () => {
    const back = [];
    for (const [n, c] of was) {   // nur Notizen, die seitdem niemand verändert hat
      const cur = notes.find(x => x.id === n.id), mine = after.find(x => x[0] === n.id);
      if (cur && mine && cur.text === mine[1]) { back.push([cur, noteCopy(cur)]); noteBack(cur, c); }
    }
    if (!back.length) return;
    try { await persist(); } catch (e) { for (const [n, c] of back) noteBack(n, c); toast("Speichern fehlgeschlagen."); }
    render();
  });
  return true;
}
function refreshTagAdmin() {
  const row = $("tagAdminRow"); if (!row) return;
  const n = tagCounts().length;
  row.hidden = !n;
  const v = row.querySelector(".set-val"); if (v) v.textContent = n ? String(n) : "";
}
/* Fenster: erst die Liste, ein Tipp auf ein Etikett zeigt im selben Fenster Umbenennen und Entfernen. Die Höhe gleitet, nichts springt. */
function openTagAdmin() {
  const body = h("div", { class: "act-body tag-sheet" });
  const swap = fill => {
    const panel = body.closest(".act-panel");
    const h0 = panel ? panel.offsetHeight : 0;
    fill();
    if (!panel || !h0 || reducedMotion() || !panel.animate) return;
    body.animate([{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }], { duration: 300, delay: 40, easing: EASE, fill: "backwards" });
    const h1 = panel.offsetHeight;
    if (Math.abs(h1 - h0) < 4) return;
    if (h1 > h0) { panel.animate([{ transform: "translateY(" + (h1 - h0) + "px)" }, { transform: "none" }], { duration: 360, easing: EASE }); return; }
    panel.style.overflow = "hidden";
    const a = panel.animate([{ height: h0 + "px" }, { height: h1 + "px" }], { duration: 360, easing: EASE });
    a.onfinish = a.oncancel = () => { panel.style.overflow = ""; };
  };
  const showList = () => {
    const list = tagCounts();
    if (!list.length) { closeActions(); return; }
    body.replaceChildren(h("div", { class: "tag-list" }, ...list.map(([t, c]) => h("button", { class: "tag-item", type: "button", onclick: () => swap(() => showOne(t)) },
      h("span", { class: "tag-name" }, "#" + t), h("span", { class: "tag-n" }, c === 1 ? tr("1 Notiz") : tr("{n} Notizen", { n: c }))))));
  };
  const showOne = t => {
    const c = (tagCounts().find(x => x[0] === t) || [t, 0])[1];
    const inp = h("input", { type: "text", id: "tagNewName", value: t, maxlength: "31", autocomplete: "off", autocapitalize: "off", spellcheck: "false", enterkeyhint: "done" });
    const msg = h("p", { class: "msg", role: "alert" }), hint = h("p", { class: "sublabel tag-hint", id: "tagMergeHint", hidden: true });
    const go = h("button", { class: "btn small", type: "submit", id: "tagRename" }, tr("Umbenennen"));
    const name = () => inp.value.trim().replace(/^#/, "");
    const upd = () => { const v = name(); go.disabled = !TAG_NAME.test(v) || v === t; msg.textContent = v && !TAG_NAME.test(v) ? tr("Nur Buchstaben, Ziffern, - und _, höchstens 30 Zeichen.") : "";
      const merge = TAG_NAME.test(v) && v.toLowerCase() !== t && tagCounts().some(x => x[0] === v.toLowerCase());
      hint.hidden = !merge; hint.textContent = merge ? tr("#{t} gibt es schon. Beide werden zusammengelegt.", { t: v.toLowerCase() }) : ""; };
    inp.addEventListener("input", upd);
    const form = h("form", { class: "tag-form", autocomplete: "off" },
      h("label", { class: "field", for: "tagNewName" }, tr("Neuer Name"), inp), msg, hint,
      h("div", { class: "row" }, go, h("button", { class: "btn small quiet", type: "button", onclick: () => swap(showList) }, tr("Zurück"))));
    form.addEventListener("submit", async e => {
      e.preventDefault(); upd(); if (go.disabled) return;
      go.disabled = true;
      const ok = await tagApply(t, name());
      if (ok && body.isConnected) swap(showList); else upd();
    });
    body.replaceChildren(
      h("p", { class: "sublabel tag-title" }, tr(c === 1 ? "#{t} steht in 1 Notiz." : "#{t} steht in {n} Notizen.", { t, n: c })),
      form,
      h("div", { class: "tag-del" },
        h("button", { class: "btn small danger", type: "button", id: "tagRemove", onclick: async () => { const ok = await tagApply(t, null); if (ok && body.isConnected) swap(showList); } }, tr("Aus allen Notizen entfernen")),
        h("p", { class: "sublabel" }, tr("Die Notizen bleiben, nur das Etikett verschwindet. Danach kannst du es rückgängig machen."))));
    upd();
  };
  showList();
  openActions(tr("Etiketten verwalten"), [], () => body);
}

/* Tippen = Lesen, langes Drücken = Bearbeiten */
const LONG_MS = 500;
function bindLongPress(el, fn, alt) {
  // fn: langer Druck mit Finger oder Maus. alt (sonst fn): Rechtsklick und Umschalt+Enter, z. B. für Tastatur und Maus
  let tm = 0, sx = 0, sy = 0;
  const stop = () => { clearTimeout(tm); tm = 0; };
  el.addEventListener("pointerdown", e => {
    el._lp = false; el._pt = e.pointerType; stop();
    diag("lp-down", e.pointerType);
    if (e.button > 0 || (e.target.closest && e.target.closest(".box"))) return;
    sx = e.clientX; sy = e.clientY;
    tm = setTimeout(() => { tm = 0; el._lp = true; diag("lp-zeit"); haptic("long"); fn(); }, LONG_MS);
  });
  el.addEventListener("pointermove", e => { if (tm && Math.hypot(e.clientX - sx, e.clientY - sy) > 10) stop(); });
  for (const ev of ["pointerup", "pointercancel", "pointerleave"]) el.addEventListener(ev, () => { if (tm) diag("lp-" + ev + "-vor-zeit"); stop(); });
  el.addEventListener("contextmenu", e => {
    e.preventDefault();
    diag("lp-contextmenu", String(el._pt) + (el._lp ? " schon-ausgeloest" : ""));
    // Android meldet beim langen Druck "contextmenu" (oft vor dem Zeitgeber, danach folgt pointercancel): genau einmal auslösen
    if (el._pt === "touch") { if (!el._lp) { stop(); el._lp = true; fn(); } return; }
    stop(); el._lp = true; (alt || fn)();
  });
  el.addEventListener("keydown", e => { if (e.key === "Enter" && e.shiftKey) { e.preventDefault(); stop(); (alt || fn)(); } });
}
const IC = {
  caret: "M7 10l5 5 5-5z", chevr: "M10 6 8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z", tri: "M9 6v12l8-6z", okc: "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z", help: "M11 18h2v-2h-2v2zm1-16C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm0-14c-2.21 0-4 1.79-4 4h2c0-1.1.9-2 2-2s2 .9 2 2c0 2-3 1.75-3 5h2c0-2.25 3-2.5 3-5 0-2.21-1.79-4-4-4z", check: "M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z", blank: "",
  link: "M3.9 12c0-1.71 1.39-3.1 3.1-3.1h4V7H7c-2.76 0-5 2.24-5 5s2.24 5 5 5h4v-1.9H7c-1.71 0-3.1-1.39-3.1-3.1zM8 13h8v-2H8v2zm9-6h-4v1.9h4c1.71 0 3.1 1.39 3.1 3.1s-1.39 3.1-3.1 3.1h-4V17h4c2.76 0 5-2.24 5-5s-2.24-5-5-5z",
  history: "M13 3a9 9 0 0 0-9 9H1l3.89 3.89.07.14L9 12H6c0-3.87 3.13-7 7-7s7 3.13 7 7-3.13 7-7 7c-1.93 0-3.68-.79-4.94-2.06l-1.42 1.42A8.954 8.954 0 0 0 13 21a9 9 0 0 0 0-18zm-1 5v5l4.28 2.54.72-1.21-3.5-2.08V8H12z",
  
  info: "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z",
  more: "M12 8c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2zm0 2c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm0 6c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2z",
  edit: "M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z",
  copy: "M16 1H4c-1.1 0-2 .9-2 2v14h2V3h12V1zm3 4H8c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h11c1.1 0 2-.9 2-2V7c0-1.1-.9-2-2-2zm0 16H8V7h11v14z",
  lock: "M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zm-6 9c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2zM9 8V6c0-1.66 1.34-3 3-3s3 1.34 3 3v2H9z",
  palette: "M12 3a9 9 0 0 0 0 18c1.1 0 2-.9 2-2 0-.5-.2-1-.5-1.3-.3-.3-.5-.8-.5-1.3 0-1.1.9-2 2-2h2.3c3 0 5.4-2.4 5.4-5.4C22.7 6.4 18 3 12 3zM6.5 12a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm3-4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm5 0a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm3 4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3z",
  trash: "M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z",
  hourglass: "M6 2v6h.01L6 8.01 10 12l-4 4 .01.01H6V22h12v-5.99h-.01L18 16l-4-4 4-3.99-.01-.01H18V2H6zm10 14.5V20H8v-3.5l4-4 4 4zm-4-5l-4-4V4h8v3.5l-4 4z",
  list: "M22 7h-9v2h9V7zm0 8h-9v2h9v-2zM5.54 11L2 7.46l1.41-1.41 2.12 2.12 4.24-4.24 1.41 1.41L5.54 11zm0 8L2 15.46l1.41-1.41 2.12 2.12 4.24-4.24 1.41 1.41L5.54 19z",
  pdf: "M20 2H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-8.5 7.5c0 .83-.67 1.5-1.5 1.5H9v2H7.5V7H10c.83 0 1.5.67 1.5 1.5v1zm5 2c0 .83-.67 1.5-1.5 1.5h-2.5V7H15c.83 0 1.5.67 1.5 1.5v3zm4-3H19v1h1.5V11H19v2h-1.5V7h3v1.5zM9 9.5h1v-1H9v1zM4 6H2v14c0 1.1.9 2 2 2h14v-2H4V6zm10 5.5h1v-3h-1v3z",
  image: "M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z",
  photo: "M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4zM9 2L7.17 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2h-3.17L15 2H9zm3 15c-2.76 0-5-2.24-5-5s2.24-5 5-5 5 2.24 5 5-2.24 5-5 5z",
  brush: "M7 14c-1.66 0-3 1.34-3 3 0 1.31-1.16 2-2 2 .92 1.22 2.49 2 4 2 2.21 0 4-1.79 4-4 0-1.66-1.34-3-3-3zm13.71-9.37l-1.34-1.34a.996.996 0 0 0-1.41 0L9 12.25 11.75 15l8.96-8.96a.996.996 0 0 0 0-1.41z",
  bell: "M12 22c1.1 0 2-.9 2-2h-4c0 1.1.9 2 2 2zm6-6v-5c0-3.07-1.63-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5s-1.5.67-1.5 1.5v.68C7.64 5.36 6 7.92 6 11v5l-2 2v1h16v-1l-2-2z",
  pin: "M16 9V4h1c.55 0 1-.45 1-1s-.45-1-1-1H7c-.55 0-1 .45-1 1s.45 1 1 1h1v5c0 1.66-1.34 3-3 3v2h5.97v7l1 1 1-1v-7H19v-2c-1.66 0-3-1.34-3-3z",
  undo: "M12.5 8c-2.65 0-5.05.99-6.9 2.6L2 7v9h9l-3.62-3.62c1.39-1.16 3.16-1.88 5.12-1.88 3.54 0 6.55 2.31 7.6 5.5l2.37-.78C21.08 11.03 17.15 8 12.5 8z",
  plus: "M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z",
  eye: "M12 4.5C7 4.5 2.73 7.61 1 12c1.73 4.39 6 7.5 11 7.5s9.27-3.11 11-7.5c-1.73-4.39-6-7.5-11-7.5zM12 17c-2.76 0-5-2.24-5-5s2.24-5 5-5 5 2.24 5 5-2.24 5-5 5zm0-8c-1.66 0-3 1.34-3 3s1.34 3 3 3 3-1.34 3-3-1.34-3-3-3z",
  redo: "M18.4 10.6C16.55 8.99 14.15 8 11.5 8c-4.65 0-8.58 3.03-9.96 7.22L3.9 16c1.05-3.19 4.05-5.5 7.6-5.5 1.95 0 3.73.72 5.12 1.88L13 16h9V7l-3.6 3.6z",
  back: "M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z",
  notes: "M14 2H6c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z",   // wie am Reiter "Notizen"
  menu: "M3 18h18v-2H3v2zm0-5h18v-2H3v2zm0-7v2h18V6H3z",
  arrowl: "M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z",
  arrowr: "M4 11h12.17l-5.59-5.59L12 4l8 8-8 8-1.41-1.41L16.17 13H4v-2z",
  arrowu: "M11 20V7.83l-5.59 5.59L4 12l8-8 8 8-1.41 1.41L13 7.83V20h-2z",
  arrowd: "M11 4v12.17l-5.59-5.59L4 12l8 8 8-8-1.41-1.41L13 16.17V4h-2z",
  search: "M15.5 14h-.79l-.28-.27A6.47 6.47 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z",
  qr: "M3 11h8V3H3v8zm2-6h4v4H5V5zM3 21h8v-8H3v8zm2-6h4v4H5v-4zM13 3v8h8V3h-8zm6 6h-4V5h4v4zM19 19h2v2h-2zM13 13h2v2h-2zM15 15h2v2h-2zM13 17h2v2h-2zM15 19h2v2h-2zM17 17h2v2h-2zM17 13h2v2h-2zM19 15h2v2h-2z",
  close: "M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z",
  selall: "M3 5h2V3c-1.1 0-2 .9-2 2zm0 8h2v-2H3v2zm4 8h2v-2H7v2zM3 9h2V7H3v2zm10-6h-2v2h2V3zm6 0v2h2c0-1.1-.9-2-2-2zM5 21v-2H3c0 1.1.9 2 2 2zm-2-4h2v-2H3v2zM9 3H7v2h2V3zm2 18h2v-2h-2v2zm8-8h2v-2h-2v2zm0 8c1.1 0 2-.9 2-2h-2v2zm0-12h2V7h-2v2zm0 8h2v-2h-2v2zm-4 4h2v-2h-2v2zm0-16h2V3h-2v2zM7 17h10V7H7v10zm2-8h6v6H9V9z"
};
function svgIcon(name, cls) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", cls || "i");
  const p = document.createElementNS(ns, "path"); p.setAttribute("d", IC[name]); svg.append(p);
  return svg;
}
/* Aktionsliste von unten: Einträge mit Symbol, Auswahlfelder erscheinen als Unterseite. */
let actEl = null;
// Schließen: das Fenster gleitet nach unten, der Schleier blendet aus. now = sofort (ein neues Fenster ersetzt das alte)
function closeActions(now) {
  const el = actEl; actEl = null;
  if (el) {
    const panel = el.querySelector(".act-panel"), scrim = el.querySelector(".act-scrim");
    if (now === true || reducedMotion() || !panel || !panel.animate) el.remove();
    else {
      el.classList.add("closing");
      // an der aktuellen Stelle festhalten: geht dabei die Tastatur zu, wächst das Fenster, und ein unten verankertes Fenster spränge mit
      const from = panel.style.transform || "none", sOp = scrim ? (scrim.style.opacity || "1") : "1";   // nach dem Zurückwischen: von der Wischlage aus weiter
      panel.style.transform = "none";
      const r = panel.getBoundingClientRect();
      panel.style.top = r.top + "px"; panel.style.bottom = "auto"; panel.style.boxSizing = "border-box"; panel.style.height = r.height + "px"; panel.style.maxHeight = "none";
      const away = Math.max(window.innerHeight, (screen && screen.height) || 0) - r.top + 24;
      const a = panel.animate([{ transform: from }, { transform: (from === "none" ? "" : from + " ") + "translateY(" + Math.round(away) + "px)" }], { duration: 260, easing: EASE_OUT, fill: "forwards" });
      if (scrim) scrim.animate([{ opacity: sOp }, { opacity: 0 }], { duration: 240, easing: "linear", fill: "forwards" });
      a.onfinish = a.oncancel = () => el.remove();
      setTimeout(() => el.remove(), 400);   // falls die Animation nie endet (Seite im Hintergrund)
    }
  }
  checkBack();
}
function openActions(title, items, startPanel) {
  nbarOff();   // die Android-Leiste sofort weg, die der Seite übernimmt (seit 1.46.2)
  items = (items || []).filter(Boolean);
  setTimeout(checkBack, 0);
  closeActions(true);
  document.querySelectorAll(".act.closing").forEach(e => e.remove());
  const list = h("div", { class: "act-list" });
  let panel = null;
  const showItems = () => list.replaceChildren(...items.map(it => {
    const b = h("button", { class: "act-item" + (it.danger ? " danger" : ""), type: "button" }, svgIcon(it.icon), h("span", null, it.label));
    if (it.panel && it.keepKb) {   // Unterfenster mit Suchfeld, Farbe und Ablauf beim Schreiben (seit 1.45.94: sonst sprang das Fenster, während die Tastatur noch zuging): die Tastatur bleibt offen, statt zu- und gleich wieder aufzuklappen (Springen, Zittern)
      const keepKb = e => { const a = document.activeElement; if (a && (a.tagName === "TEXTAREA" || (a.tagName === "INPUT" && a.type !== "checkbox"))) e.preventDefault(); };
      b.addEventListener("pointerdown", keepKb); b.addEventListener("mousedown", keepKb);
    }
    b.addEventListener("click", () => {
      if (it.panel) {
        // übrige Unterfenster: erst geht die Tastatur zu, dann gleitet das Fenster zur neuen Höhe (nicht beides zugleich)
        if (it.keepKb) showPanel(it.label, it.panel); else afterKeyboard(() => { if (actEl && panel && panel.isConnected) showPanel(it.label, it.panel); });
        return;
      }
      if (it.run(b) !== true) closeActions();
    });
    return b;
  }));
  const showPanel = (ttl, build) => {
    const h0 = panel && list.childElementCount ? panel.offsetHeight : 0;   // beim ersten Öffnen gleitet das ganze Fenster herein
    list.replaceChildren(h("p", { class: "sublabel act-title" }, ttl), build(), h("div", { class: "act-done" },
      h("button", { class: "btn small primary", type: "button", onclick: closeActions }, tr("Fertig"))));
    if (!panel || !h0 || reducedMotion() || !panel.animate) return;
    list.animate([{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }], { duration: 300, delay: 40, easing: EASE, fill: "backwards" });   // der neue Inhalt blendet weich ein
    const h1 = panel.offsetHeight;
    if (Math.abs(h1 - h0) < 4) return;
    if (h1 > h0) {
      // Wächst das Fenster, steht es sofort in voller Größe und gleitet nur nach oben (transform): das läuft auf dem Grafikchip
      // und bleibt flüssig, auch wenn gerade die Liste aufgebaut wird. Eine Höhen-Animation musste jedes Bild neu setzen (Zittern).
      panel.animate([{ transform: "translateY(" + (h1 - h0) + "px)" }, { transform: "none" }], { duration: 360, easing: EASE });
      return;
    }
    panel.style.overflow = "hidden";   // kein Springen: die Höhe gleitet zur neuen Größe
    let a = panel.animate([{ height: h0 + "px" }, { height: h1 + "px" }], { duration: 360, easing: EASE });
    // Ändert sich währenddessen das Fenster (Tastatur), gleitet die Höhe ab der aktuellen Lage zum neuen Ziel weiter, statt am Ende zu springen
    const retarget = () => {
      if (!a || !panel.isConnected) return;
      const cur = panel.getBoundingClientRect().height;
      a.oncancel = null; a.cancel();
      const to = panel.offsetHeight;
      if (Math.abs(to - cur) < 2) { end(); return; }
      a = panel.animate([{ height: cur + "px" }, { height: to + "px" }], { duration: 240, easing: EASE });
      a.onfinish = end;
    };
    const vv = window.visualViewport;
    const end = () => { a = null; panel.style.overflow = ""; window.removeEventListener("resize", retarget); if (vv) vv.removeEventListener("resize", retarget); };
    window.addEventListener("resize", retarget); if (vv) vv.addEventListener("resize", retarget);
    a.onfinish = end; a.oncancel = end;
  };
  panel = h("div", { class: "act-panel", role: "dialog", "aria-modal": "true", "aria-label": title }, list);
  actEl = h("div", { class: "act" }, h("div", { class: "act-scrim", onclick: closeActions }), panel);
  document.body.append(actEl);
  if (startPanel) showPanel(title, startPanel); else showItems();
  if (!reducedMotion() && panel.animate) {   // das Fenster gleitet ganz von unten herein, der Schleier blendet dazu ein
    panel.animate([{ transform: "translateY(100%)" }, { transform: "none" }], { duration: 380, easing: EASE_IN });
    const scrim = actEl.querySelector(".act-scrim");
    if (scrim) scrim.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, easing: "linear" });
  }
}
async function setRemind(id, ts, repeat) {
  const n = notes.find(x => x.id === id); if (!n) return false;
  if (n.locked) { toast("Notiz ist gesperrt. Zum Bearbeiten erst entsperren (Schloss unten in der Notiz)."); return false; }
  if (ts > 0 && ts <= Date.now()) { toast("Die Erinnerung liegt in der Vergangenheit."); return false; }
  const was = noteCopy(n);
  if (ts > 0) { n.remind = ts; delete n.remindDone; const r = cleanRepeat(repeat); if (r) { n.repeat = r; n.rbase = ts; } else { delete n.repeat; delete n.rbase; } guardExpiry(n); } else { delete n.remind; delete n.remindDone; delete n.repeat; delete n.rbase; }
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return false; }
  render();
  if (!document.querySelector(".act:not(.closing) .act-panel")) toast(ts > 0 ? tr("Erinnerung neu gesetzt: {when}", { when: whenLabel(ts) }) : "Erinnerung entfernt");   // im offenen Glocken-Fenster steht der Stand schon darin
  return true;
}
async function setColor(id, c) {
  const n = notes.find(x => x.id === id); if (!n) return;
  if (n.locked) { toast("Notiz ist gesperrt. Zum Bearbeiten erst entsperren (Schloss unten in der Notiz)."); return; }
  const was = noteCopy(n);
  n.color = cleanColor(c);
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  render();
}
/* Drehrad wie beim Stellen der Uhrzeit: eine Spalte, die einrastet; die Mitte ist die Auswahl.
   Bedienbar mit Wischen, Antippen eines Eintrags und den Pfeiltasten. */
function wheel(labels, sel, onPick, label) {
  const ROW = 40;
  const col = h("div", { class: "wheel", role: "listbox", tabindex: "0", "aria-label": label });
  let idx = Math.max(0, Math.min(labels.length - 1, sel)), timer = 0;
  const items = () => [...col.children];
  const mark = () => items().forEach((el, i) => { el.setAttribute("aria-selected", String(i === idx)); el.classList.toggle("on", i === idx); });
  const go = (i, smooth) => { idx = Math.max(0, Math.min(labels.length - 1, i)); col.scrollTo({ top: idx * ROW, behavior: smooth && !reducedMotion() ? "smooth" : "auto" }); mark(); onPick(idx); };
  const fill = ls => col.replaceChildren(...ls.map((t, i) => h("div", { class: "wheel-item", role: "option", onclick: () => go(i, true) }, t)));
  fill(labels); mark();
  col.addEventListener("scroll", () => {
    clearTimeout(timer);
    timer = setTimeout(() => { const i = Math.round(col.scrollTop / ROW); if (i !== idx) { idx = Math.max(0, Math.min(labels.length - 1, i)); mark(); onPick(idx); haptic("tick"); } }, 90);
  }, { passive: true });
  col.addEventListener("keydown", e => {
    if (e.key === "ArrowDown") { e.preventDefault(); go(idx + 1, true); }
    else if (e.key === "ArrowUp") { e.preventDefault(); go(idx - 1, true); }
  });
  return {
    el: col,
    show: () => requestAnimationFrame(() => { col.scrollTop = idx * ROW; mark(); }),   // erst sichtbar lässt sich die Spalte stellen
    setLabels: ls => { labels = ls; items().forEach((el, i) => { el.textContent = ls[i]; }); },
    setItems: ls => {   // andere Anzahl (z. B. bis 31 Tage, bis 12 Wochen): Auswahl bleibt, höchstens auf das neue Ende gekürzt
      labels = ls; fill(ls);
      const i = Math.min(idx, ls.length - 1), changed = i !== idx; idx = i;
      col.scrollTop = idx * ROW; mark(); if (changed) onPick(idx);
    }
  };
}
function remindPanel(n, apply, has, curTs, curRep) {
  apply = apply || ((ts, r) => setRemind(n.id, ts, r));
  if (has === undefined) has = hasRemind(n);
  if (curTs === undefined) curTs = n && hasRemind(n) ? n.remind : 0;
  return () => {
    const adv = true;   // für alle gleich: das Fenster bleibt nach der Zeitwahl offen, darunter steht die Wiederholung (wiederkehrende Erinnerungen gehören zum Kern, auch in Einfach)
    let rep = cleanRepeat(curRep !== undefined ? curRep : n && n.repeat), cur = curTs > Date.now() ? curTs : 0;
    const box = h("div", { class: "chips" }), status = h("p", { class: "sublabel", style: "margin-top:8px" });
    // "Eigene Zeit": ein unsichtbares Feld liegt über dem Chip, der Tipp trifft also das Feld selbst und öffnet gleich die Auswahl von Datum und Uhrzeit
    const custom = h("input", { type: "datetime-local", class: "chip-pick", "aria-label": tr("Eigene Zeit") });
    const pick = async ts => {
      if (!adv) { closeActions(); apply(ts, rep); return; }
      if (!(ts > Date.now())) { apply(ts, rep); return; }
      const ok = await apply(ts, rep);
      if (ok !== false) { cur = ts; showTimes(); }   // abgelehnt (z. B. gesperrte Notiz): nichts als gesetzt anzeigen
    };
    custom.addEventListener("change", () => { const t = fromLocalInput(custom.value); if (t) pick(t); });
    const showTimes = () => {
      box.replaceChildren(...[...remindPresets(Date.now()).map(([label, ts]) => h("button", { class: "chip", type: "button", "aria-pressed": adv ? String(!!cur && toLocalInput(cur) === toLocalInput(ts)) : "false", onclick: () => pick(ts) }, tr(label))),
        h("span", { class: "chip chip-own" }, tr("Eigene Zeit"), custom),
        has || cur ? h("button", { class: "chip", type: "button", onclick: () => { closeActions(); apply(0, ""); } }, tr("Keine Erinnerung")) : null].filter(Boolean));
      status.textContent = adv && cur ? tr("Erinnerung: {when}", { when: whenLabel(cur) }) : "";
      status.hidden = !status.textContent;
    };
    showTimes();
    const body = h("div", { class: "act-body" }, box);
    if (adv) {   // Wiederholung (Erweitert): bei gesetzter Erinnerung gilt eine neue Wahl sofort, sonst gilt sie für die nächste Zeitwahl
      const repRow = h("div", { class: "chips rep-row", role: "group", "aria-label": tr("Wiederholung") });
      // Eigene Zeit: "Alle [2] [Tage]" mit zwei Drehrädern wie beim Stellen der Uhrzeit, gilt mit "Übernehmen"
      const pr = parseRepeat(rep), isOwn = !!pr && pr.k > 1;
      const UNITS = ["day", "week", "month", "year"];
      const unitName = (u, k) => tr(k === 1 ? { day: "Tag", week: "Woche", month: "Monat", year: "Jahr" }[u] : { day: "Tage", week: "Wochen", month: "Monate", year: "Jahre" }[u]);
      let ownK = isOwn ? pr.k : 2, ownUnit = isOwn ? pr.u : "day";
      const nums = u => Array.from({ length: REPEAT_MAX[u] }, (_, i) => String(i + 1));   // je Einheit bis 31 Tage, 12 Wochen, 12 Monate, 10 Jahre
      let numWheel = null;
      const unitWheel = wheel(UNITS.map(u => unitName(u, ownK)), UNITS.indexOf(ownUnit), i => {
        ownUnit = UNITS[i];
        if (numWheel) { numWheel.setItems(nums(ownUnit)); ownK = Math.min(ownK, REPEAT_MAX[ownUnit]); }
      }, tr("Einheit"));
      numWheel = wheel(nums(ownUnit), ownK - 1, i => { ownK = i + 1; unitWheel.setLabels(UNITS.map(u => unitName(u, ownK))); }, tr("Abstand"));
      const ownMsg = h("p", { class: "msg rep-msg" });
      let ownOpen = isOwn;
      const ownRow = h("div", { class: "rep-own" },
        h("div", { class: "wheels" }, h("span", { class: "wheel-pre" }, LANG === "en" ? "Every" : "Alle"), numWheel.el, unitWheel.el),
        h("button", { class: "btn small primary", type: "button", onclick: () => {
          ownMsg.textContent = ""; rep = cleanRepeat(ownUnit + ":" + ownK); const pp = parseRepeat(rep); ownOpen = !!pp && pp.k > 1;
          if (cur > Date.now()) apply(cur, rep); showRep();
        } }, tr("Übernehmen")));
      const showRep = () => {
        const p = parseRepeat(rep), own = !!p && p.k > 1;
        repRow.replaceChildren(...[["", "Nie"], ["day", "Täglich"], ["week", "Wöchentlich"], ["month", "Monatlich"], ["year", "Jährlich"]].map(([v, l]) =>
          h("button", { class: "chip", type: "button", "aria-pressed": String(rep === v && !ownOpen), onclick: () => { rep = v; ownOpen = false; if (cur > Date.now()) apply(cur, rep); showRep(); } }, tr(l))),
          h("button", { class: "chip", type: "button", "aria-pressed": String(own || ownOpen), "aria-expanded": String(ownOpen), onclick: () => { ownOpen = true; showRep(); numWheel.show(); unitWheel.show(); } }, own ? repeatLabel(rep).replace(/^./, c => c.toUpperCase()) : tr("Eigener Abstand")));
        ownRow.hidden = !ownOpen; ownMsg.hidden = !ownOpen;
      };
      showRep();
      if (ownOpen) { numWheel.show(); unitWheel.show(); }
      body.append(status, h("p", { class: "sublabel", style: "margin:12px 0 8px" }, tr("Wiederholung")), repRow, ownRow, ownMsg);
    }
    return body;
  };
}
// Cursor über den Leisten halten: Beim Schreiben ganzseitig (neue Notiz, Bearbeiten) liegen unten die Werkzeugleiste und bei Listen die Pfeile.
// Das Nachscrollen des Browsers kennt diese Leisten nicht, bei offener Tastatur rutscht die Zeile mit dem Cursor sonst dahinter.
let caretMirror = null, caretRaf = 0;
function caretBottom(ta) {   // Unterkante der Cursorzeile im Fenster, gemessen an einer unsichtbaren Kopie des Textes bis zum Cursor
  const cs = getComputedStyle(ta);
  const d = caretMirror || (caretMirror = h("div", { "aria-hidden": "true" }));
  for (const k of ["fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "paddingTop", "paddingLeft", "paddingRight", "borderTopWidth", "borderLeftWidth", "borderRightWidth", "boxSizing", "overflowWrap", "wordBreak", "tabSize", "hyphens"]) d.style[k] = cs[k];
  d.style.cssText += ";position:fixed;left:-9999px;top:0;visibility:hidden;white-space:pre-wrap;border-style:solid;border-color:transparent;width:" + ta.getBoundingClientRect().width + "px";
  d.textContent = ta.value.slice(0, ta.selectionEnd);
  const mark = document.createElement("span"); mark.textContent = "\u200b"; d.append(mark);
  if (!d.isConnected) document.body.append(d);
  const y = mark.offsetTop + mark.offsetHeight;
  return ta.getBoundingClientRect().top + y - ta.scrollTop;
}
function keepCaret() {
  caretRaf = 0;
  const ta = document.activeElement;
  if (!ta || ta.tagName !== "TEXTAREA" || ta.selectionStart !== ta.selectionEnd) return;
  const sc = ta.closest("#pageWrite, .note.open");
  if (!sc || sc.scrollHeight <= sc.clientHeight) return;
  let lim = sc.getBoundingClientRect().bottom;
  const vv = window.visualViewport; if (vv) lim = Math.min(lim, vv.offsetTop + vv.height);
  for (const b of sc.querySelectorAll(".time-hint.on, .ck-tools.on, .w-bar, .note-bar")) { const r = b.getBoundingClientRect(); if (r.height && r.top < lim && r.bottom > lim - 200) lim = r.top; }
  const over = caretBottom(ta) + 10 - lim;
  if (over > 0) sc.scrollTop += Math.ceil(over);
}
function keepCaretSoon() { if (!caretRaf) caretRaf = requestAnimationFrame(() => requestAnimationFrame(keepCaret)); }   // nach dem Mitwachsen des Feldes messen
document.addEventListener("input", e => { if (e.target && e.target.tagName === "TEXTAREA") keepCaretSoon(); }, true);
document.addEventListener("selectionchange", () => { const a = document.activeElement; if (a && a.tagName === "TEXTAREA") keepCaretSoon(); });
window.addEventListener("resize", keepCaretSoon);   // Tastatur geht auf
if (window.visualViewport) window.visualViewport.addEventListener("resize", keepCaretSoon);
// Zurück aus der Vollseite. Im Editor wird dabei gespeichert, wenn sich etwas geändert hat (Verwerfen: Menü > Änderungen verwerfen).
// Abbild der offenen Seite, das nach unten wegsinkt, während darunter schon die Liste steht (go) oder verschwindet, wenn die Seite doch bleibt (drop)
// die sichtbare offene Notiz (nie eine Kopie in einem versteckten Abschnitt, nie das Abbild, das gerade wegsinkt)
function openSheet() { return [...document.querySelectorAll("ul li.note.open")].find(li => li.getClientRects().length) || null; }
function slideGhost(li) {
  nbarOff();   // die Android-Leiste sofort weg, die der Seite übernimmt (seit 1.46.2)
  if (li && li._slideEnd) li._slideEnd();   // gleitet sie gerade noch herein: das Abbild entsteht aus der fertigen Lage
  if (reducedMotion() || !li || !li.animate) return null;
  const g = li.cloneNode(true);
  g.querySelectorAll("[id]").forEach(e => e.removeAttribute("id"));
  const src = li.querySelectorAll("textarea, input"), dst = g.querySelectorAll("textarea, input");
  src.forEach((e, i) => { if (dst[i]) dst[i].value = e.value; });
  g.removeAttribute("role"); g.removeAttribute("aria-modal"); g.setAttribute("aria-hidden", "true");
  const H = li.offsetHeight, W = li.offsetWidth;
  // feste Größe: schließt sich die Tastatur während des Wegsinkens, darf das Abbild nicht mitwachsen
  g.style.cssText += ";z-index:10;pointer-events:none;inset:0 auto auto 0;width:" + W + "px;height:" + H + "px;";
  document.body.append(g);
  g.scrollTop = li.scrollTop;
  const slot = li.previousElementSibling && li.previousElementSibling.classList.contains("ghost") ? li.previousElementSibling : null;
  const at = slot ? slot.getBoundingClientRect() : null;
  g.drop = () => { g.remove(); noteSlotPeek(null); };
  const out = backOut, swiped = !!(out && li.style.transform), from = swiped ? li.style.transform : "none";
  const shadow = li.style.boxShadow || BACK_SHADOW;
  const dir = swiped && out.edge ? -1 : 1;
  // Schließen sieht immer aus wie Zurück in Android (seit 1.45.93 auch beim Pfeil, mit der Zurück-Taste und nach dem Speichern;
  // vorher sank die Notiz dort nach unten weg): kleiner werden, zur Seite hinaus und dabei ausblenden. Nach dem Zurückwischen
  // aus der Wischlage heraus. Nur Lage, Größe und Deckkraft gleiten (seit 1.45.91), so läuft es ganz auf der Grafikseite und stockt
  // nicht, wenn der Hauptthread kurz beschäftigt ist. Die Ecken bleiben, wie sie beim Loslassen waren; ohne Wischen bleiben sie
  // eckig (ein Abrunden zu Beginn wäre ein sichtbarer Ruck). Kante und Schatten: eine Notiz ohne Farbe hat denselben Grund wie die
  // Liste dahinter und wäre beim Kleinerwerden sonst nicht zu sehen; solange sie den Bildschirm füllt, liegen sie außerhalb.
  g.go = () => { g.style.boxShadow = shadow; g.style.overflow = "hidden"; if (swiped) g.style.borderRadius = li.style.borderRadius || "28px";
      const a = g.animate(backExitFrames(from, dir * W * 0.62), { duration: BACK_MS, easing: BACK_EASE, fill: "forwards" }); a.onfinish = () => g.remove();
      // Die Karte derselben Notiz in der Liste erscheint erst, wenn das Abbild weggeglitten ist: sonst scheinen Rand und Knöpfe durch
      const id = li.dataset.id;
      // Steht die Karte schon sichtbar an ihrem Platz (seit 1.46.1), bleibt sie einfach stehen; nur wenn sie woanders hinkommt
      // (bearbeitet, rückt nach oben), blendet sie dort ein.
      if (slot) noteSlotPeek(li);
      requestAnimationFrame(() => { const card = id && [...document.querySelectorAll("ul li.note[data-id]")].find(c => c.dataset.id === id && !c.classList.contains("open") && !c.classList.contains("ghost"));
        if (card && at) { const r = card.getBoundingClientRect(); if (Math.abs(r.top - at.top) < 2 && Math.abs(r.left - at.left) < 2) return; }
        if (card && card.animate) card.animate([{ opacity: 0 }, { opacity: 0, offset: 0.55 }, { opacity: 1 }], { duration: BACK_MS + 20, easing: "ease-out" }); }); };
  return g;
}
/* Beim Zurück aus einer Notiz (seit 1.46.1): ihr Platzhalter in der Liste zeigt die geschlossene Karte, so hat die Liste dahinter
   kein Loch, wie die Übersicht hinter den Einstellungen. Die Karte darin ist ein stilles Abbild: ohne Kennung, nicht bedienbar, für
   Vorlesehilfen verborgen, und nur so lange da, wie das Zurück dauert. noteSlotPeek(null) räumt sie weg. */
function noteSlotPeek(li) {
  document.querySelectorAll("ul li.ghost.peek").forEach(x => { if (!li || x !== li.previousElementSibling) { x.classList.remove("peek"); x.replaceChildren(); } });
  const s = li && li.previousElementSibling;
  if (!s || !s.classList.contains("ghost") || s.classList.contains("peek")) return s && s.classList.contains("ghost") ? s : null;
  const n = notes.find(x => x.id === li.dataset.id); if (!n) return null;
  const c = noteCard(n, Date.now(), li.classList.contains("expired"), true);
  c.removeAttribute("data-id"); c.removeAttribute("id"); c.querySelectorAll("[id]").forEach(e => e.removeAttribute("id"));
  c.classList.add("slot-card"); c.setAttribute("aria-hidden", "true"); c.inert = true;
  s.replaceChildren(c); s.classList.add("peek");
  return s;
}
const settleGhost = (g, ok) => { if (g) { if (ok) g.go(); else g.drop(); } };
/* Aussehen beim Zurückwischen (Android 13+): Lage, Ecken und Schatten wachsen mit dem Finger (e von 0 bis 1).
   Gemeinsam für das echte Wischen und das Vorwärmen, damit beide genau dieselben Stufen zeichnen. */
/* Zurückwischen bei Fenstern von unten (seit 1.46.0): Auswahl, Hilfe, Farbwahl, Zeichnen. Das Fenster folgt dem Finger nach unten
   und wird eine Spur kleiner, der Schleier dahinter wird lichter; beim Loslassen gleitet es von dort weiter hinaus. */
function backSheetLook(el, e) {
  el.style.transform = "translateY(" + (e * 56).toFixed(1) + "px) scale(" + (1 - e * 0.05).toFixed(4) + ")";
  el.style.transformOrigin = "50% 100%";
  const sc = el._backScrim; if (sc) sc.style.opacity = String(1 - e * 0.45);
}
function backLook(el, e, edge) {
  el.style.transform = "translateX(" + ((edge ? -1 : 1) * e * 28).toFixed(1) + "px) scale(" + (1 - e * 0.1).toFixed(4) + ")";
  el.style.borderRadius = Math.round(e * 28) + "px";
  el.style.overflow = "hidden";
  // Kante und Schatten: eine Notiz ohne Farbe hat denselben Grund wie die Liste dahinter und wäre beim Verkleinern sonst unsichtbar
  el.style.boxShadow = e > 0.01 ? "0 0 0 1px color-mix(in srgb, var(--outline) " + Math.round(e * 55) + "%, transparent), 0 " + Math.round(e * 14) + "px " + Math.round(e * 40) + "px rgba(0,0,0," + (e * 0.38).toFixed(3) + ")" : "";
}
/* Vorwärmen fürs Zurückwischen (seit 1.45.93): Beim ersten Wischen nach dem Start musste die Grafik die mitwachsenden Ecken, den
   weichen Schatten und die Glasleiste in der verkleinerten Notiz erst vorbereiten; das hakte spürbar, ab dem zweiten Mal nicht mehr.
   Deshalb gehen kleine, praktisch unsichtbare Stücke (Deckkraft 0,4 %, kein Inhalt aus den Notizen) einmal jede Stufe des Wischens
   durch, vier Stufen je Bild, und eines gleitet zum Schluss hinaus wie das Abbild nach dem Loslassen. Danach ist alles wieder weg.
   Das geschieht schon auf dem Sperrbildschirm, gleich nach dem Startbild, während man den Finger auflegt oder das Passwort tippt:
   Wer gleich nach dem Entsperren wischt, war sonst schneller als das Vorwärmen. Hat es dort nicht geklappt, folgt es nach dem
   Entsperren, sobald sich nichts mehr bewegt. Nur in der App (nur dort gibt es das Zurückwischen), einmal je Start. Echtes Wischen
   und Sperren brechen es ab. */
let backWarm = 0, backWarmEl = null, backWarmTimer = 0, backDrag = false;   // backWarm: 0 noch nicht, 1 läuft, 2 erledigt
function backWarmSteps() {   // jede Stufe (Ecken, Unschärfe, Versatz), die beim Wischen vorkommen kann, genau einmal
  const out = [], seen = new Set();
  for (let k = 1; k <= 2000; k++) {
    const e = k / 2000; if (e <= 0.01) continue;
    const s = Math.round(e * 28) + "," + Math.round(e * 40) + "," + Math.round(e * 14);
    if (!seen.has(s)) { seen.add(s); out.push(e); }
  }
  return out;
}
function animsRunning() {   // läuft gerade sichtbar etwas (Seitenwechsel, Einblenden)? Endlose Bewegungen zählen nicht
  try { return document.getAnimations().some(a => a.playState === "running" && isFinite(a.effect ? a.effect.getComputedTiming().endTime : 0)); } catch (e) { return false; }
}
function scheduleBackWarm(ms) {
  const n = window.ChiffreNative;
  if (backWarm || !n || typeof n.setBackActive !== "function") return;
  clearTimeout(backWarmTimer);
  let tries = 0;
  const go = () => {
    if (backWarm) return;
    if (document.hidden || backDrag || backWarmEl) { backWarmTimer = setTimeout(go, 1000); return; }
    if (animsRunning() && ++tries < 8) { backWarmTimer = setTimeout(go, 500); return; }
    runBackWarm();
  };
  backWarmTimer = setTimeout(go, ms);
}
function runBackWarm() {
  backWarm = 1;
  const steps = backWarmSteps(), t0 = performance.now(), PER = 4;   // vier Stufen je Bild: nach gut 20 Bildern fertig
  const sheets = [];
  for (let j = 0; j < PER; j++) {   // nebeneinander (2 x 2), damit keines ein anderes verdeckt
    const sh = h("div", { class: "back-warm-sheet" }, h("p", {}, "Chiffre"), h("div", { class: "back-warm-bar" }));
    sh.style.left = (j % 2) * 240 + "px"; sh.style.top = Math.floor(j / 2) * 240 + "px";
    sheets.push(sh);
  }
  const wrap = h("div", { class: "back-warm", "aria-hidden": "true" }, sheets);
  document.body.append(wrap); backWarmEl = wrap;
  let i = 0, frames = 0, last = t0, gap = 0;
  const step = () => {
    if (backWarmEl !== wrap) return;   // abgebrochen
    const t = performance.now(); gap = Math.max(gap, t - last); last = t;
    if (i < steps.length) { frames++; for (const sh of sheets) if (i < steps.length) backLook(sh, steps[i++], 0); requestAnimationFrame(step); return; }
    const sheet = sheets[0];
    for (const sh of sheets.slice(1)) sh.remove();
    const done = () => requestAnimationFrame(() => requestAnimationFrame(() => {
      if (backWarmEl !== wrap) return;
      wrap.remove(); backWarmEl = null; backWarm = 2;
      diag("vorwaermen", steps.length + " stufen in " + frames + " bildern, groesste luecke " + Math.round(gap) + "ms, " + Math.round(performance.now() - t0) + "ms" + (key ? "" : ", gesperrt"));
    }));
    if (reducedMotion() || !sheet.animate) { done(); return; }   // ohne Bewegung gibt es auch kein Hinausgleiten
    // wie das Abbild nach dem Loslassen (slideGhost): seitlich hinaus, kleiner werden, ausblenden
    const a = sheet.animate([{ transform: sheet.style.transform, opacity: 1, offset: 0 }, { opacity: 1, offset: 0.55 }, { transform: "translateX(149px) scale(0.8)", opacity: 0, offset: 1 }], { duration: BACK_MS, easing: BACK_EASE, fill: "forwards" });
    a.onfinish = done;
  };
  requestAnimationFrame(step);
}
function stopBackWarm(why) {   // Sperren oder echtes Wischen: abbrechen, beim nächsten Entsperren neu versuchen (enterApp)
  clearTimeout(backWarmTimer);
  if (!backWarmEl) return;
  backWarmEl.remove(); backWarmEl = null;
  if (backWarm === 1) { backWarm = 0; diag("vorwaermen-abbruch", why); }
}
// Tastatur offen? Die Fenstergröße allein verrät es nicht sicher (direkt nach dem Start ist die Vergleichshöhe noch die der offenen Tastatur),
// deshalb zählt auf dem Handy auch ein Textfeld mit Fokus.
function keyboardUp() {
  if (document.body.classList.contains("kb")) return true;
  const a = document.activeElement;
  const typing = !!a && (a.tagName === "TEXTAREA" || (a.tagName === "INPUT" && !/^(checkbox|radio|button|submit|range|file|color)$/.test(a.type)));
  try { return typing && window.matchMedia("(pointer: coarse)").matches; } catch (e) { return false; }
}
// Ist die Tastatur offen, geht sie zuerst zu; erst wenn das Fenster seine Größe wieder hat, läuft die Bewegung (sonst ruckelt alles mit dem Fenster)
function afterKeyboard(fn) {
  if (!keyboardUp() || reducedMotion()) { fn(); return; }
  let done = false, t = 0;
  const finish = () => { if (done) return; done = true; clearTimeout(t); window.removeEventListener("resize", bump); fn(); };
  const bump = () => { clearTimeout(t); t = setTimeout(finish, 140); };
  window.addEventListener("resize", bump);
  t = setTimeout(finish, 260);   // kommt gar keine Größenänderung, war die Tastatur nicht wirklich offen
  try { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); } catch (e) {}
}
let closingNote = false;
function closeNote() {
  if (!openId && !readId) return false;
  if (closingNote) return true;
  if (keyboardUp() && !reducedMotion() && !backOut) {   // nach dem Zurückwischen nicht warten: das Abbild entsteht sofort aus der Wischlage
    closingNote = true;
    afterKeyboard(() => { closingNote = false; closeNoteNow(); });
    return true;
  }
  return closeNoteNow();
}
function closeNoteNow() {
  if (!openId && !readId) return false;
  if (readId && !openId && readTrail.length) {   // über einen Verweis gekommen: zurück zur vorigen Notiz
    let prev = readTrail.pop();
    while (prev && !notes.some(x => x.id === prev)) prev = readTrail.pop();
    if (prev) { const g = slideGhost(openSheet()); readId = prev; armedId = null; render(); settleGhost(g, true); return true; }
  }
  readTrail = [];
  const li = openSheet();   // nicht das Abbild, das gerade wegsinkt
  const g = slideGhost(li);
  if (openId && li && li._dirty && li._dirty()) {
    if (!li._saving) { li._saving = true; Promise.resolve(li._save(g)).then(ok => settleGhost(g, ok === true), () => settleGhost(g, false)).finally(() => { li._saving = false; }); }   // bleibt offen, falls Speichern abgelehnt wird (leerer Text, Erinnerung in der Vergangenheit)
    else settleGhost(g, false);
    return true;
  }
  settleGhost(g, true);
  const wasEdit = openId;
  armedId = null; openId = null; readId = null;
  dropEditDraft(wasEdit);   // ohne Änderungen geschlossen: kein Entwurf mehr
  // Gleitet ein Abbild hinaus, baut sich die Liste erst danach im Hintergrund neu auf (seit 1.46.1): im Moment des Loslassens soll
  // nichts anderes Arbeit machen. Bis dahin ist die offene Seite schon herausgenommen, ihre Karte steht an ihrem Platz.
  if (g && li) { li.remove(); requestAnimationFrame(() => setTimeout(() => { if (!openId && !readId) render(); }, 0)); }   // fest über der Liste: Herausnehmen verschiebt nichts
  else render();
  return true;
}
function startEdit(id) {
  const n = notes.find(x => x.id === id);
  if (n && n.locked) { openId = null; readId = id; armedId = null; render(); toast("Notiz ist gesperrt. Zum Bearbeiten erst entsperren (Schloss unten in der Notiz)."); return; }
  openId = id; readId = null; armedId = null; render();
  focusEditor(id);
}
// Beim Öffnen steht der Cursor im Textfeld und die Tastatur geht auf
function focusEditor(id) {
  const ta = document.getElementById("edit-" + id); if (!ta) return;
  const doFocus = () => {
    const t = document.getElementById("edit-" + id); if (!t) return;
    try { t.focus({ preventScroll: true }); const l = t.value.length; t.setSelectionRange(l, l); } catch (e) {}
  };
  // Gleitet die Seite gerade herein, geht die Tastatur erst auf, wenn sie angekommen ist (sonst ruckelt das Layout mitten im Gleiten)
  const li = ta.closest("ul li.note.open"), anims = li && li.getAnimations ? li.getAnimations() : [];
  if (anims.length) Promise.allSettled(anims.map(a => a.finished)).then(() => requestAnimationFrame(() => setTimeout(doFocus, 50))); else doFocus();   // erst nach dem letzten Bild der Bewegung, damit der Tastaturstart nicht mitten hinein fällt
}
async function lockNote(id) {   // aus der Leseansicht: sperrt gegen Bearbeiten und Abhaken
  const n = notes.find(x => x.id === id); if (!n || n.locked) return;
  n.locked = true;
  try { await persist(); } catch (e) { delete n.locked; toast("Speichern fehlgeschlagen."); return; }
  render(); toast("Notiz gesperrt");
}
// Schloss in der Leseansicht (seit 1.45.92): entsperrt nur, die Notiz bleibt zum Lesen offen. Bearbeiten danach mit dem Stift,
// der an derselben Stelle erscheint; wer mit der Tastatur kam, landet gleich auf ihm.
async function unlockNote(id) {
  const n = notes.find(x => x.id === id); if (!n || !n.locked) return;
  const fromBar = !!(document.activeElement && document.activeElement.closest && document.activeElement.closest(".note-bar"));
  const was = noteCopy(n);
  delete n.locked;
  if (n.auto && !isNever(n) && n.expires <= Date.now()) n.auto = false;   // schon abgelaufen: nicht beim Entsperren verschwinden lassen, sondern fragen (seit 1.45.93)
  try { await persist(); } catch (e) { noteBack(n, was); toast("Speichern fehlgeschlagen."); return; }
  render(); toast("Notiz entsperrt");
  if (fromBar) { const pen = document.querySelector("li.note.open .note-bar [aria-label='" + tr("Bearbeiten") + "']"); if (pen) try { pen.focus({ preventScroll: true }); } catch (e) {} }
}
function penIcon() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", "pen");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", "M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z");
  svg.append(p);
  return svg;
}
function lockIcon(cls) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", cls || "lk");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", "M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zm-6 9c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2zM9 8V6c0-1.66 1.34-3 3-3s3 1.34 3 3v2H9z");
  svg.append(p);
  return svg;
}
// Rückgängig / Wiederholen: eigener Verlauf aus Schnappschüssen von Titel und Text
function makeHistory(titleEl, taEl) {
  const snap = () => titleEl.value + "\u0000" + taEl.value;
  let hist = [snap()], hpos = 0, restoring = false, ht = 0;
  const mkb = (icon, label, fn) => h("button", { class: "btn icon", type: "button", "aria-label": tr(label), onclick: fn }, svgIcon(icon));
  const undo = mkb("undo", "Rückgängig", () => go(-1)), redo = mkb("redo", "Wiederholen", () => go(1));
  const sync = () => { undo.disabled = hpos <= 0; redo.disabled = hpos >= hist.length - 1; };
  const push = () => {
    clearTimeout(ht); const sn = snap(); if (sn === hist[hpos]) { sync(); return; }
    hist.length = hpos + 1; hist.push(sn); if (hist.length > 200) hist.shift(); hpos = hist.length - 1; sync();
  };
  const go = d => {
    push(); const np = hpos + d; if (np < 0 || np >= hist.length) return;
    hpos = np; const sn = hist[hpos], i = sn.indexOf("\u0000");
    restoring = true; titleEl.value = sn.slice(0, i); taEl.value = sn.slice(i + 1); taEl.dispatchEvent(new Event("input")); restoring = false;
    sync();
  };
  const onType = () => { if (restoring) return; undo.disabled = false; clearTimeout(ht); ht = setTimeout(push, 350); };
  titleEl.addEventListener("input", onType); taEl.addEventListener("input", onType);
  const reset = () => { clearTimeout(ht); hist = [snap()]; hpos = 0; sync(); };
  sync();
  return { undo, redo, reset };
}
function noteCard(n, now, expired, probe) {
  const st = status(n, now);
  const isEdit = !probe && openId === n.id, isRead = !probe && readId === n.id;
  const isOpen = isEdit || isRead;
  const main = h("button", { class: "note-main", type: "button", "aria-expanded": String(isOpen), onclick: ev => {
      if (ev.currentTarget._lp) { ev.currentTarget._lp = false; return; }
      if (isOpen) return;   // die offene Notiz ist eine ganze Seite: Zurück-Pfeil schließt, ein Tipp auf den Text nicht
      if (selecting()) { toggleSelect(n.id); return; }   // Mehrfachauswahl: Tippen wählt weiter aus
      afterKeyboard(() => burnGate(n, () => {   // z. B. aus dem Suchfeld: erst Tastatur zu, dann gleitet die Notiz herein
        armedId = null; readTrail = [];   // aus der Liste geöffnet: kein Rückweg über alte Verweise
        if (tapMode() === "edit" && !expired && !n.locked && !isChecklist(n.text)) { openId = n.id; readId = null; }   // Checklisten und gesperrte Notizen öffnen zum Lesen (Abhaken)
        else { readId = n.id; openId = null; }
        render();
        if (openId === n.id) focusEditor(n.id);
        else if (searchTerm()) requestAnimationFrame(() => {   // beim Lesen gleich zum ersten Treffer
          const mk = document.querySelector('li.note.open mark.hit');
          if (mk) mk.scrollIntoView({ block: "center", behavior: reducedMotion() ? "auto" : "smooth" });
        });
      }));
    } },
    n.text.trim() ? markHits(readId === n.id ? inlineLinks(isChecklist(n.text) ? checklistNode(n, isOpen) : plainNode(n, isOpen), n) : (isChecklist(n.text) ? checklistNode(n, isOpen) : plainNode(n, isOpen))) : null,
    n.draw ? drawSvg(n.draw, "draw-prev") : null,
    thumbsNode(n, isOpen),
    noteRow(n, now),
    h("span", { class: "meta" }, h("span", { class: "state " + st.cls, title: n.locked ? tr("Gesperrt") : null }, n.locked ? lockIcon() : null, st.text), isNever(n) || !isOpen ? null : h("span", null, dateFmt.format(n.expires))),   // geschlossene Karte: "läuft in 3 Tagen ab" reicht, das Datum steht in der offenen Notiz
    burnLive(n) ? h("span", { class: "burn-tag" }, tr("Löscht sich nach dem Lesen")) : null
  );
  bindLongPress(main, () => { if (probe || isEdit) return; if (isRead) startEdit(n.id); else toggleSelect(n.id); }, () => { if (!isEdit) startEdit(n.id); });   // langer Druck in der Liste: Mehrfachauswahl, in der Leseansicht: Bearbeiten. Rechtsklick und Umschalt+Enter: Bearbeiten
  const bar = h("div", { class: "bar" }, h("i", { class: st.cls, style: "width:" + Math.round(st.frac * 100) + "%" }));
  const li = h("li", { "data-id": n.id, class: "note" + (expired ? " expired" : "") + (isOpen ? " open" : "") + (isEdit ? " editing" : "") + (isRead ? " reading" : "") + (selected.has(n.id) ? " sel" : "") + (isNever(n) ? " never" : "") + (n.done ? " finished" : "") + (!expired && isSoon(n, now) ? " urgent" : "") + (!expired && isDue(n, now) ? " due" : "") }, main, bar);
  if (n.color) li.dataset.c = n.color;
  if (!expired && !isOpen && isDue(n, now)) {   // fällig: roter Punkt vor dem Titel (statt eines Randes), wie am Reiter "Notizen"
    const tgt = main.querySelector(".nh, .ckh") || main.querySelector(".ck-list .ckt") || main.querySelector(".note-text");
    if (tgt) tgt.prepend(h("span", { class: "due-dot", "aria-hidden": "true" }));
  }
  let menuItems = () => [];
  let toolsEl = null, hintEl = null;
  let onSave = () => {};
  let flushThen = fn => fn();
  let barParts = null;
  // Gesperrt: die Glocke meldet es sofort, statt erst ein Fenster zu öffnen, dessen Zeiten dann abgelehnt werden (seit 1.45.92)
  let onBell = () => n.locked ? toast("Notiz ist gesperrt. Für eine Erinnerung erst entsperren (Schloss unten in der Notiz).") : openActions(tr("Erinnern am"), [], remindPanel(n));
  if (isOpen) {
    li.setAttribute("role", "dialog"); li.setAttribute("aria-modal", "true"); li.setAttribute("aria-label", tr("Notiz"));
    const hasR = hasRemind(n) && !n.remindDone;
    const pinBtn = h("button", { class: "btn icon", type: "button", "aria-label": tr(n.pinned ? "Angeheftet, zum Lösen tippen" : "Oben anheften"), "aria-pressed": String(!!n.pinned), onclick: e => {
      if (!isEdit) { togglePin(n.id); return; }
      const box = document.getElementById("pin-" + n.id); if (!box) return;
      box.checked = !box.checked; e.currentTarget.setAttribute("aria-pressed", String(box.checked));
    } }, svgIcon("pin"));
    li.insertBefore(h("div", { class: "note-head" },
      // oben links steht, wohin es geht (seit 1.45.94, wie "Notizen" beim Schreiben): zur Liste, oder über einen Verweis zurück zur vorigen Notiz
      h("button", { class: "btn icon head-back", type: "button", onclick: () => closeNote() }, svgIcon("back"),
        h("span", { class: "head-back-l" }, tr(isRead && readTrail.length ? "Zurück" : "Notizen"))),
      h("span", { class: "note-head-r" },
        h("button", { class: "btn icon", type: "button", "aria-label": tr("Erinnerung"), "aria-pressed": String(hasR), onclick: () => onBell() }, svgIcon("bell")),
        pinBtn,
        isEdit ? h("button", { class: "btn small primary note-save", type: "button", onclick: () => onSave() }, tr("Speichern")) : null)), li.firstChild);
    if (burnLive(n)) li.insertBefore(h("p", { class: "warnbox burn-banner", role: "note" }, burnText(n)), li.children[1] || null);
  }
  const rg = isOpen ? null : ringNode(n, now, st);
  if (rg) li.append(rg);
  if (n.pinned) {
    li.classList.add("pinned");
    li.append(h("button", { class: "pin", type: "button", "aria-label": tr("Angeheftet, zum Lösen tippen"), onclick: e => { e.stopPropagation(); togglePin(n.id); } },
      pinIcon()));
  }

  if (!expired && !isOpen && !isDue(n, now)) {
    li.classList.add("has-fin");
    li.append(h("button", { class: "fin", type: "button", "aria-pressed": String(!!n.done), "aria-label": tr(n.done ? "Erledigt, tippen für wieder offen" : "Als erledigt markieren"), onclick: e => { e.stopPropagation(); setDone(n.id, !n.done); } }, checkIcon()));
  }

  const delBtn = h("button", { class: "btn small danger" + (armedId === n.id ? " armed" : ""), type: "button", onclick: () => onDelete(n.id) }, armedId === n.id ? tr("Wirklich löschen") : tr("Löschen"));

  if (expired) {
    li.append(h("div", { class: "note-actions" },
      h("button", { class: "btn small primary", type: "button", onclick: () => extend(n.id, 7) }, tr("+7 Tage")),
      h("button", { class: "btn small", type: "button", onclick: () => extend(n.id, 30) }, tr("+30 Tage")),
      delBtn));
  }
  if (!expired && isDue(n, now) && !isEdit) {
    li.append(h("div", { class: "note-actions" },
      h("button", { class: "btn small primary", type: "button", onclick: () => finishDue(n.id) }, tr("Erledigt")),
      h("button", { class: "btn small", type: "button", onclick: () => snoozeRemind(n.id, 3600000) }, tr("+1 Std.")),
      h("button", { class: "btn small", type: "button", onclick: () => snoozeRemind(n.id, DAY) }, tr("+1 Tag"))));
  }
  const lockedMsg = () => toast("Notiz ist gesperrt. Zum Bearbeiten erst entsperren (Schloss unten in der Notiz).");
  const vaultItem = noLock() ? null : { icon: "lock", label: tr("Tresor sperren"), run: () => { lock(); } };
  const delItem = fn => { let armed = false; return { icon: "trash", label: tr("Löschen"), danger: true, run: b => {
    if (!armed) { armed = true; b.querySelector("span").textContent = tr("Wirklich löschen"); setTimeout(() => { armed = false; if (b.isConnected) b.querySelector("span").textContent = tr("Löschen"); }, 4000); return true; }
    fn();
  } }; };
  const barBtn = (icon, label, fn) => h("button", { class: "btn icon", type: "button", "aria-label": tr(label), onclick: fn }, svgIcon(icon));
  if (isRead) {
    const sp = splitTitle(n.text);
    const readCopy = () => copyNote((sp.title.trim() ? sp.title.trim() + "\n" : "") + sp.body);
    // Reihenfolge wie überall: Ablauf, Farbe, Checkliste, Kopieren, frühere Fassungen, Sperren, Löschen. In Einfach ohne
    // "Bearbeiten" (der Stift unten rechts macht dasselbe) und ohne "Alle abhaken". Gesperrt steht oben "Notiz entsperren"
    // (in beiden Modi, wie das Schloss unten rechts), Bearbeiten erst danach (seit 1.45.92)
    menuItems = hist => [
      n.locked ? { icon: "lock", label: tr("Notiz entsperren"), run: () => unlockNote(n.id) }
        : advMode() ? { icon: "edit", label: tr("Bearbeiten"), run: () => startEdit(n.id) } : null,
      { icon: "hourglass", label: tr("Ablauf ändern"), panel: () => h("div", { class: "act-body" }, n.locked ? h("p", { class: "sublabel" }, tr("Gesperrt: zum Bearbeiten erst unten auf das Schloss tippen")) : expiryChoices(n, (k, v) => { closeActions(); if (k === "days") extend(n.id, v); else if (k === "time") setExpiryAt(n.id, v); else setNever(n.id); })) },
      { icon: "palette", label: tr("Farbe ändern"), panel: () => h("div", { class: "act-body" }, n.locked ? (lockedMsg(), h("p", { class: "sublabel" }, tr("Gesperrt: zum Bearbeiten erst unten auf das Schloss tippen"))) : colorPicker(n.color || "", c => setColor(n.id, c), tr("Farbe der Notiz"))) },
      ...(advMode() && isChecklist(n.text) && !n.locked && ckNeedsSort(n.text) ? [{ icon: "list", label: tr("Erledigte nach unten sortieren"), run: () => ckNoteOp(n.id, ckSortDone, "Erledigte nach unten sortiert") }] : []),
      ...(advMode() && isChecklist(n.text) && !n.locked && ckHasOpen(n.text) ? [{ icon: "list", label: tr("Alle abhaken"), run: () => ckBulkNote(n.id, true) }] : []),
      ...(isChecklist(n.text) && !n.locked && ckHasDone(n.text) ? [{ icon: "undo", label: tr("Alle Haken entfernen"), run: () => ckUncheckNote(n.id) }] : []),
      ...(isChecklist(n.text) && !n.locked && n.text.split("\n").some(ckDone) ? [{ icon: "trash", label: tr("Erledigte Punkte löschen"), run: () => ckNoteOp(n.id, ckDropDone, "Erledigte Punkte gelöscht") }] : []),
      ...(advMode() ? [{ icon: "search", label: tr("In Notiz suchen"), run: () => { setTimeout(() => openNoteFind(li, null), 80); } }] : []),
      { icon: "copy", label: tr("Kopieren"), run: readCopy },
      ...(advMode() ? [{ icon: "qr", label: tr("Als QR-Code teilen"), panel: () => cf1SharePanel(n) }] : []),
      ...(advMode() && !expired && !n.locked ? [{ icon: "lock", label: tr("Notiz sperren"), run: () => { lockNote(n.id); } }] : []),
      hist,
      vaultItem,
      // Gesperrt: schon der erste Tipp sagt Bescheid, ohne "Wirklich löschen" (seit 1.45.93)
      n.locked ? { icon: "trash", label: tr("Löschen"), danger: true, run: () => { toast("Notiz ist gesperrt. Zum Löschen erst entsperren (Schloss unten in der Notiz)."); } } : delItem(() => removeNote(n.id, "Gelöscht"))
    ];
    // Gesperrt: unten rechts das Schloss statt des Stifts. Antippen entsperrt nur, die Notiz bleibt zum Lesen offen; danach steht
    // dort der Stift. So sind Entsperren und Bearbeiten zwei sichtbare Schritte (seit 1.45.92; vorher entsperrte der Stift still)
    barParts = { l: [], m: [], r: [n.locked ? barBtn("lock", "Entsperren", () => unlockNote(n.id)) : barBtn("edit", "Bearbeiten", () => startEdit(n.id))] };
    const lr = linksRow(n.text); if (lr) li.append(lr);
    const bl = backlinksRow(n); if (bl) li.append(bl);
    if (n.locked) li.append(h("div", { class: "note-read" },   // nur der Zustand; Bearbeiten (Stift) und Kopieren (Menü) gibt es schon
      h("span", null, tr("Gesperrt: zum Bearbeiten erst unten auf das Schloss tippen"))));
  }
  if (isEdit) {
    const ta = h("textarea", { id: "edit-" + n.id, autocomplete: "off", "aria-label": tr("Notiz bearbeiten") });
    // Entwurf (seit 1.45.88): ungespeicherte Änderungen von vorhin, nur die geänderten Teile; alles andere wie gespeichert
    const pend = editDraftFor(n), has = k => !!pend && Object.prototype.hasOwnProperty.call(pend, k);
    const parts = splitTitle(has("text") && typeof pend.text === "string" ? pend.text : n.text);
    const titleIn = h("input", { type: "text", class: "title-in", id: "title-" + n.id, maxlength: "80", autocomplete: "off", "aria-label": tr("Titel (optional)"), placeholder: tr("Titel") });
    const titleWrap = h("div", { class: "title-wrap" }, titleIn, penIcon());
    titleIn.value = parts.title;
    ta.value = parts.body;
    bindChecklistKeys(ta);
    const editLinks = cleanLinks(has("links") ? pend.links : n.links, n.id);
    const onLinkPicked = id => {
      const tgt = notes.find(x => x.id === id); if (!tgt) return;
      const l = noteLabel(tgt);
      const ex = editLinks.find(e => e.i === id); if (ex) ex.l = l; else editLinks.push({ i: id, l });
      insertLinkText(ta, l);
    };
    const pickLink = () => openLinkPicker(n.id, editLinks, onLinkPicked);
    bindLinkTrigger(ta, pickLink);
    toolsEl = ckTools(ta);
    hintEl = timeHint(ta, () => fromLocalInput(remindIn.value), ts => {
      remindIn.value = toLocalInput(ts); editRemindChips._custom = undefined;
      remindIn.dispatchEvent(new Event("input", { bubbles: true }));
      toast(tr("Erinnerung beim Speichern: {when}", { when: whenLabel(ts) }));
    });
    const ext = expiryChoices(n, (k, v) => flushThen(() => k === "days" ? extend(n.id, v) : k === "time" ? setExpiryAt(n.id, v) : setNever(n.id)), true);
    const autoBox = h("input", { type: "checkbox", id: "auto-" + n.id });
    autoBox.checked = has("auto") && !isNever(n) ? pend.auto === true : !!n.auto;
    // die Zeile oben ("wird in … gelöscht" / "läuft in … ab") folgt der Wahl sofort
    const syncAutoState = () => {
      const el = li.querySelector(".meta .state"), last = el && el.lastChild;
      if (last && last.nodeType === 3) last.textContent = status(Object.assign({}, n, { auto: autoBox.checked }), Date.now()).text;
    };
    autoBox.addEventListener("change", syncAutoState);
    const autoRow = () => {   // im Fenster "Ablauf ändern": Auto-Löschen gehört zum Ablauf
      const cb = h("input", { type: "checkbox" }); cb.checked = autoBox.checked;
      cb.addEventListener("change", () => { autoBox.checked = cb.checked; syncAutoState(); });
      return h("label", { class: "check", style: "margin-top:12px" }, cb, tr("Nach Ablauf automatisch löschen"));
    };
    let editColor = has("color") ? cleanColor(pend.color) : (n.color || "");
    let editBurn = has("burn") && advMode() ? cleanBurn(pend.burn) : burnMode(n);
    const burnBox = h("div", { class: "chips", role: "group", "aria-label": tr("Nach dem Lesen löschen") });
    const burnHint = h("p", { class: "sublabel" });
    const showBurn = () => { burnChips(burnBox, editBurn, v => { editBurn = v; showBurn(); }); burnHint.textContent = burnHintText(editBurn); };
    showBurn();
    const setEditColor = c => { editColor = c; if (c) li.dataset.c = c; else delete li.dataset.c; };   // die Seite färbt sich sofort
    if (has("color")) setEditColor(editColor);
    let editDraw = n.draw || null;
    const drawBox = h("div", { class: "draw-box" });
    const drawBtn = h("button", { class: "btn small", type: "button" });
    const showDraw = () => {
      drawBox.replaceChildren();
      drawBox.hidden = !editDraw;
      if (editDraw) {   // Tippen auf die Zeichnung öffnet das Zeichenblatt, wie „Zeichnung bearbeiten“
        const pv = drawSvg(editDraw, "draw-prev");
        pv.setAttribute("role", "button"); pv.setAttribute("tabindex", "0"); pv.setAttribute("aria-label", tr("Zeichnung öffnen")); pv.style.cursor = "pointer";
        pv.addEventListener("click", () => drawBtn.click());
        pv.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); drawBtn.click(); } });
        drawBox.append(pv);
      }
      if (editDraw) drawBox.append(h("button", { class: "btn small", type: "button", onclick: () => { editDraw = null; showDraw(); } }, tr("Zeichnung entfernen")));
      drawBtn.textContent = tr(editDraw ? "Zeichnung bearbeiten" : "Zeichnen");
    };
    drawBtn.addEventListener("click", () => openDraw(editDraw, r => { editDraw = r; showDraw(); }));
    showDraw();
    const editImgs = imgListOf(n);
    const imgBox = h("div", { class: "imgedit" });
    const showImgs = () => {
      imgBox.replaceChildren(...imgThumbList(editImgs, i => { revokeUrls(removeImgAt(editImgs, i)); showImgs(); }));
      imgBox.hidden = !editImgs.length;
    };
    showImgs();
    const lockBox = h("input", { type: "checkbox", id: "lock-" + n.id });
    lockBox.checked = has("lock") ? pend.lock === true : !!n.locked;
    const pinBox = h("input", { type: "checkbox", id: "pin-" + n.id });
    pinBox.checked = has("pin") ? pend.pin === true : !!n.pinned;
    const remindIn = h("input", { type: "datetime-local", id: "remind-" + n.id });
    if (hasRemind(n)) remindIn.value = toLocalInput(n.remind);
    let editRepeat = hasRemind(n) ? cleanRepeat(n.repeat) : "";
    if (has("remind")) {   // eine inzwischen vergangene Erinnerung aus dem Entwurf gilt nicht (Speichern lehnte sie ab)
      const r = Number(pend.remind) || 0;
      if (r > Date.now()) { remindIn.value = toLocalInput(r); editRepeat = cleanRepeat(pend.repeat || ""); }
      else if (r === 0) { remindIn.value = ""; editRepeat = ""; }
    }
    const editRemindChips = h("div", { class: "chips", role: "group" });
    const remindLabel = h("label", { class: "field", for: "remind-" + n.id, style: "margin-top:10px" }, tr("Datum und Uhrzeit"), remindIn);
    buildRemindChips(editRemindChips, remindIn, null, remindLabel);
    remindIn.addEventListener("input", () => buildRemindChips(editRemindChips, remindIn, null, remindLabel));
    // Zeichnen, Bild, Foto und Kopieren stehen hinter "Mehr", damit die Knopfreihe ruhig bleibt
    const moreRow = h("div", { class: "row row-more" },
      drawBtn,
      h("button", { class: "btn small", type: "button", onclick: () => pickImages(false, editImgs, showImgs) }, tr("Bild")),
      h("button", { class: "btn small", type: "button", onclick: () => pickImages(true, editImgs, showImgs) }, tr("Foto")),
      h("button", { class: "btn small", type: "button", onclick: () => copyNote((titleIn.value.trim() ? titleIn.value.trim() + "\n" : "") + ta.value) }, tr("Kopieren")));
    moreRow.hidden = true;
    const moreToggle = h("button", { class: "btn small has-chev", type: "button", "aria-expanded": "false", onclick: e => {
      const btn = e.currentTarget;
      smoothly(() => {
        moreRow.hidden = !moreRow.hidden;
        btn.setAttribute("aria-expanded", String(!moreRow.hidden));
        layoutTiles();
      });
    } }, tr("Mehr"));
    const moreSummary = [colorName(n.color), hasRemind(n) && !n.remindDone ? tr("Erinnerung") : "", n.pinned ? tr("Angeheftet") : "", n.locked ? tr("Gesperrt") : "", autoDel(n) && !isNever(n) ? tr("Löscht automatisch") : "", burnMode(n) ? tr("Lese-und-weg") : ""].filter(Boolean).join(" · ") || tr("Erinnerung · Ablauf · Farbe · Sperren");
    const edCopy = () => copyNote((titleIn.value.trim() ? titleIn.value.trim() + "\n" : "") + ta.value);
    // Das Feld zeigt die Erinnerung nur minutengenau: gleiche Minute heißt unverändert (sonst gilt eine fällige Notiz beim Schließen als geändert)
    const remindVal = () => { const v = fromLocalInput(remindIn.value) || 0; return v && hasRemind(n) && Math.floor(v / 60000) === Math.floor(n.remind / 60000) ? n.remind : v; };
    const doSave = () => saveEdit(n.id, joinTitle(titleIn.value, ta.value), autoBox.checked, editColor, pinBox.checked, editDraw, editImgs, remindVal(), lockBox.checked, editRepeat, advMode() ? editBurn : undefined, editLinks);
    const editDirty = () => (advMode() && editBurn !== burnMode(n)) || joinTitle(titleIn.value, ta.value) !== n.text || (editColor || "") !== (n.color || "") || pinBox.checked !== !!n.pinned || lockBox.checked !== !!n.locked
      || (!isNever(n) && autoBox.checked !== !!n.auto) || remindVal() !== (hasRemind(n) ? n.remind : 0) || (remindVal() ? editRepeat : "") !== (hasRemind(n) ? cleanRepeat(n.repeat) : "") || (editDraw || null) !== (n.draw || null)
      || editImgs.some(i => i.pending) || editImgs.map(i => i.id).join() !== (n.img || []).join() || editLinks.map(e => e.i).join() !== cleanLinks(n.links, n.id).map(e => e.i).join();
    // Dauert das Speichern spürbar (Bilder, PDF), zeigt „Speichern“ nach SAVE_BUSY_MS die Anzeige, auch auf dem Abbild g
    const busySave = async g => {
      setEditBusy([li.querySelector(".note-save"), g && g.querySelector(".note-save")].filter(Boolean));
      try { return await doSave(); } finally { setEditBusy(null); }
    };
    // Ablauf, Löschen und Co. wirken sofort und schließen die Seite: ungespeicherte Änderungen werden vorher gesichert
    flushThen = async fn => { if (editDirty() && !(await busySave())) return; fn(); };
    li._save = busySave; li._dirty = editDirty;
    // Entwurf: nur, was sich gegenüber der gespeicherten Fassung geändert hat (Bilder und Zeichnung nicht)
    li._draft = () => {
      const d = {}, txt = joinTitle(titleIn.value, ta.value), rv = remindVal(), base = hasRemind(n) ? n.remind : 0;
      if (txt !== n.text) d.text = txt;
      if ((editColor || "") !== (n.color || "")) d.color = editColor || "";
      if (pinBox.checked !== !!n.pinned) d.pin = pinBox.checked;
      if (lockBox.checked !== !!n.locked) d.lock = lockBox.checked;
      if (!isNever(n) && autoBox.checked !== !!n.auto) d.auto = autoBox.checked;
      if (rv !== base || (rv ? editRepeat : "") !== (base ? cleanRepeat(n.repeat) : "")) { d.remind = rv; d.repeat = rv ? editRepeat : ""; }
      if (advMode() && editBurn !== burnMode(n)) d.burn = editBurn;
      if (editLinks.map(e => e.i).join() !== cleanLinks(n.links, n.id).map(e => e.i).join()) d.links = editLinks.map(e => ({ i: e.i, l: e.l }));
      if (!Object.keys(d).length) return null;
      d.at = Date.now();
      return d;
    };
    const keepDraft = () => { if (!draftRestoring && openId === n.id) { syncOpenEdit(); saveDraftSoon(); } };
    li.addEventListener("input", keepDraft, true); li.addEventListener("change", keepDraft, true);   // auch Ereignisse, die nicht aufsteigen (Erinnerung)
    if (pend && editFresh.has(n.id)) { editFresh.delete(n.id); setTimeout(() => toast("Ungespeicherte Änderungen wiederhergestellt."), 0); }
    onSave = () => { if (!li._saving) { li._saving = true; const run = () => { const g = slideGhost(li); Promise.resolve(busySave(g)).then(ok => settleGhost(g, ok === true), () => settleGhost(g, false)).finally(() => { li._saving = false; }); }; afterKeyboard(run); } };
    onBell = () => openActions(tr("Erinnern am"), [], remindPanel(n, (ts, rp) => {
      if (ts > 0 && ts <= Date.now()) { toast("Die Erinnerung liegt in der Vergangenheit."); return; }
      editRepeat = ts > 0 ? cleanRepeat(rp) : "";
      remindIn.value = ts > 0 ? toLocalInput(ts) : ""; remindIn.dispatchEvent(new Event("input"));
      const bb = li.querySelector('.note-head [aria-label="Erinnerung"], .note-head [aria-label="Reminder"]'); if (bb) bb.setAttribute("aria-pressed", String(ts > 0));
      if (ts > 0 && !document.querySelector(".act:not(.closing) .act-panel")) toast(tr("Erinnerung: {when}", { when: whenLabel(ts) }));
    }, !!fromLocalInput(remindIn.value), fromLocalInput(remindIn.value), editRepeat));
    const ablaufPanel = () => h("div", { class: "act-body" }, expiryChoices(n, (k, v) => { closeActions(); flushThen(() => k === "days" ? extend(n.id, v) : k === "time" ? setExpiryAt(n.id, v) : setNever(n.id)); }), isNever(n) ? null : autoRow(),
          advMode() ? burnSection(() => editBurn, v => { editBurn = v; showBurn(); }, () => setTimeout(() => openActions(tr("Ablauf ändern"), [], ablaufPanel), 0)) : null);
    // wie beim Lesen, oben "Änderungen verwerfen", sobald etwas geändert ist
    menuItems = hist => [
      editDirty() ? { icon: "undo", label: tr("Änderungen verwerfen"), run: () => { armedId = null; openId = null; readId = null; dropEditDraft(n.id); render(); } } : null,
      { icon: "hourglass", label: tr("Ablauf ändern"), keepKb: true, panel: ablaufPanel },
      { icon: "palette", label: tr("Farbe ändern"), keepKb: true, panel: () => h("div", { class: "act-body" }, colorPicker(editColor, c => {
          const sw = li.querySelector('.more-body .sw[data-c="' + c + '"]'); if (sw) sw.click(); else setEditColor(c);
        }, tr("Farbe der Notiz"))) },
      ...(advMode() && ckNeedsSort(ta.value) ? [{ icon: "list", label: tr("Erledigte nach unten sortieren"), run: () => ckTextOp(ta, ckSortDone) }] : []),
      ...(advMode() && ckHasOpen(ta.value) ? [{ icon: "list", label: tr("Alle abhaken"), run: () => ckTextOp(ta, ckCheckAll) }] : []),
      ...(ckHasDone(ta.value) ? [{ icon: "undo", label: tr("Alle Haken entfernen"), run: () => ckTextOp(ta, l => ckUncheckAll(l, n)) }] : []),
      ...(ta.value.split("\n").some(ckDone) ? [{ icon: "trash", label: tr("Erledigte Punkte löschen"), run: () => ckTextOp(ta, ckDropDone) }] : []),
      ...(advMode() ? [{ icon: "search", label: tr("In Notiz suchen"), run: () => { setTimeout(() => openNoteFind(li, ta), 80); } }] : []),
      { icon: "copy", label: tr("Kopieren"), run: edCopy },
      advMode() && !expired ? { icon: "lock", label: tr("Notiz sperren"), run: () => { lockNow(); } } : null,
      hist,
      vaultItem,
      expired ? null : delItem(() => removeNote(n.id, "Gelöscht"))
    ].filter(Boolean);
    const hs = makeHistory(titleIn, ta), undoBtn = hs.undo, redoBtn = hs.redo;
    // Auge: speichert, falls etwas geändert ist, und zeigt die Notiz zum Lesen. Gesperrt wird nur über "Notiz sperren" im Menü (Erweitert).
    const toRead = async () => {
      if (!notes.find(x => x.id === n.id)) return;
      if (editDirty() && !(await busySave())) return;
      openId = null; readId = n.id; armedId = null; render();
    };
    // "Notiz sperren": speichert, sperrt gegen Bearbeiten und Abhaken und zeigt die Notiz zum Lesen (Stift entsperrt wieder)
    const lockNow = async () => {
      const live = notes.find(x => x.id === n.id); if (!live) return;
      const wasDirty = editDirty();
      lockBox.checked = true;
      if (wasDirty) { if (!(await busySave())) { lockBox.checked = !!live.locked; return; } }
      else { live.locked = true; try { await persist(); } catch (e) { delete live.locked; lockBox.checked = false; toast("Speichern fehlgeschlagen."); return; } }
      openId = null; readId = n.id; armedId = null; render(); toast("Notiz gesperrt");
    };
    barParts = { l: [barBtn("plus", "Hinzufügen", () => openActions(tr("Hinzufügen"), [
        { icon: "image", label: tr("Bild"), run: () => { pickImages(false, editImgs, showImgs); } },
        { icon: "photo", label: tr("Foto"), run: () => { pickImages(true, editImgs, showImgs); } },
        pdfOk() ? { icon: "pdf", label: tr("PDF"), run: () => { pickPdf(editImgs, showImgs); } } : null,
        { icon: "brush", label: tr(editDraw ? "Zeichnung bearbeiten" : "Zeichnen"), run: () => { drawBtn.click(); } },
        advMode() ? linkMenuItem(n.id, editLinks, onLinkPicked) : null])),
      barBtn("list", "Checkliste", () => toggleChecklistText(ta))], m: [undoBtn, redoBtn], r: [barBtn("eye", "Lesen", toRead)] };
    const taWrap = h("div", { class: "ta-wrap" }, ta); bindFieldFill(taWrap, ta);
    li.append(h("div", { class: "note-body" },
      titleWrap,
      taWrap,
      drawBox,
      imgBox,
      linksRow(n.text),
      h("details", { class: "more" },
        h("summary", null, h("span", null, tr("Weitere Optionen")), h("span", { class: "sublabel" }, moreSummary)),
        h("div", { class: "more-body" },
          h("div", { id: "remindsec-" + n.id }, h("p", { class: "sublabel", style: "margin-bottom:8px" }, tr("Erinnern am")), editRemindChips, remindLabel),
          h("div", null, h("p", { class: "sublabel", style: "margin-bottom:8px" }, tr("Ablauf neu setzen, gerechnet ab jetzt")), ext),
          h("label", { class: "check", for: "pin-" + n.id }, pinBox, tr("Oben anheften")),
          h("label", { class: "check", for: "lock-" + n.id }, lockBox, tr("Notiz sperren (gegen Bearbeiten und Abhaken)")),
          h("div", null, h("p", { class: "sublabel", style: "margin-bottom:8px" }, tr("Farbe")), colorPicker(editColor, setEditColor, tr("Farbe der Notiz"))),
          isNever(n) ? null : h("label", { class: "check", for: "auto-" + n.id }, autoBox, tr("Nach Ablauf automatisch löschen")),
          advMode() ? h("div", { id: "burnsec-" + n.id }, h("p", { class: "sublabel", style: "margin-bottom:8px" }, tr("Nach dem Lesen löschen")), burnBox, burnHint) : null,
          h("div", { class: "row" },
            h("button", { class: "btn small", type: "button", onclick: () => toggleChecklistText(ta) }, tr("Checkliste")),
            moreToggle,
            expired ? null : delBtn),
          moreRow))));
  }
  if (isOpen && barParts) {
    barParts.r.push(h("button", { class: "btn icon", type: "button", "aria-label": tr("Mehr"), "aria-haspopup": "dialog", onclick: () => openActions(tr("Mehr"), menuItems(histItem(notes.find(x => x.id === n.id) || n, li))) }, svgIcon("more")));
    if (hintEl) li.append(hintEl);
    if (toolsEl) li.append(toolsEl);
    li.append(h("div", { class: "note-bar" }, h("span", { class: "note-bar-l" }, barParts.l), h("span", { class: "note-bar-m" }, barParts.m), h("span", { class: "note-bar-r" }, barParts.r)));
  }
  return li;
}

/* Zeile unter dem Text: Zeit-Etikett der Erinnerung (heute / diese Woche / später) und Etiketten-Symbole */
function urgencyOf(ts, now) {
  const a = new Date(ts), b = new Date(now);
  const dd = Math.round((new Date(a.getFullYear(), a.getMonth(), a.getDate()) - new Date(b.getFullYear(), b.getMonth(), b.getDate())) / DAY);
  return dd <= 0 ? "today" : dd <= 6 ? "week" : "later";
}
function noteRow(n, now) {
  const rem = hasRemind(n) && !n.remindDone && !n.done;
  const lk = (n.id === readId || n.id === openId) ? 0 : liveLinks(n).length;   // geöffnet: die Verweise stehen ohnehin darunter
  if (!rem && !lk) return null;
  let pill = null;
  if (rem) {
    const w = whenLabel(n.remind, now), label = (w.charAt(0).toUpperCase() + w.slice(1)) + (n.repeat ? " · " + repeatLabel(n.repeat) : "");
    pill = h("span", { class: "remind-line", "data-u": urgencyOf(n.remind, now), title: isDue(n, now) ? tr("Erinnerung: {when}", { when: remindText(n.remind) }) : tr("Erinnert am {when}", { when: remindText(n.remind) }) }, bellIcon(), h("span", null, label));
  }
  return h("span", { class: "note-row" }, pill,
    lk ? h("span", { class: "lk-n", title: lk === 1 ? tr("1 Verweis") : tr("{n} Verweise", { n: lk }) }, svgIcon("link"), String(lk)) : null);
}
/* Fokus: nur das Wichtigste. Reihenfolge: fällige Erinnerungen, Abgelaufenes, Erinnerungen später heute, läuft bald ab, angeheftet */
let focusAll = false;
function focusOn() { return viewMode() === "focus" && !focusAll; }
function focusPick(allLive, allGone, now) {
  const seen = new Set(), out = [];
  const add = (list, gone) => { for (const n of list) { if (out.length >= 4) return; if (seen.has(n.id) || n.done) continue; seen.add(n.id); out.push([n, gone]); } };
  const end = new Date(now); end.setHours(23, 59, 59, 999);
  add(allLive.filter(n => isDue(n, now)).sort((a, b) => a.remind - b.remind), false);
  add(allGone.slice().sort((a, b) => a.expires - b.expires), true);
  add(allLive.filter(n => hasRemind(n) && !n.remindDone && n.remind > now && n.remind <= Math.max(end.getTime(), now + DAY)).sort((a, b) => a.remind - b.remind), false);
  add(allLive.filter(n => isSoon(n, now)).sort((a, b) => a.expires - b.expires), false);
  add(allLive.filter(n => n.pinned), false);
  return out;
}
/* Kopieren: die Zwischenablage wird nach 30 Sekunden wieder geleert */
let clipTimer = null;
// Webadressen im Notiztext erkennen (nur zum bequemen Kopieren, Chiffre öffnet nichts von selbst)
const URL_RE = /(?:https?:\/\/|www\.)[^\s<>"'\u00ab\u00bb]+/gi;
function urlsOf(text) {
  const out = [];
  for (const m of (text || "").matchAll(URL_RE)) {
    let u = m[0].replace(/[.,;:!?)\]}]+$/, "");
    if (/^www\./i.test(u)) u = "https://" + u;
    if (u.replace(/^https?:\/\//i, "").length < 4) continue;
    if (!out.includes(u)) out.push(u);
    if (out.length >= 4) break;
  }
  return out;
}
function linksRow(text) {
  const links = urlsOf(text);
  return links.length ? h("div", { class: "note-links" }, links.map(u =>
    h("button", { class: "btn small", type: "button", title: u, onclick: () => copyNote(u) }, links.length === 1 ? tr("Link kopieren") : tr("Link kopieren") + ": " + urlLabel(u)))) : null;
}
function urlLabel(u) {
  const h = u.replace(/^https?:\/\//i, "").replace(/^www\./i, "").replace(/[/?#].*$/, "");
  return h.length > 26 ? h.slice(0, 25) + "…" : h;
}
async function copyNote(text) {
  const t = text.trim();
  if (!t) { toast("Nichts zu kopieren."); return; }
  const ms = Number(window.__clipMs) || 30000;
  const n = window.ChiffreNative;
  if (n && typeof n.copyText === "function") {
    try { n.copyText(t); haptic("confirm"); toast("Kopiert. Die Zwischenablage wird in 30 Sekunden geleert."); }
    catch (e) { toast("Kopieren nicht möglich."); }
    return;
  }
  try { await navigator.clipboard.writeText(t); }
  catch (e) { toast("Kopieren nicht erlaubt."); return; }
  toast("Kopiert. Chiffre versucht, die Zwischenablage in 30 Sekunden zu leeren.");
  clearTimeout(clipTimer);
  clipTimer = setTimeout(async () => {
    try { if ((await navigator.clipboard.readText()) === t) await navigator.clipboard.writeText(""); } catch (e) {}
  }, ms);
}

/* Markierten Text über das Menü von Android kopieren oder ausschneiden: geht in der App wie der Kopieren-Knopf über die
   Android-Hülle (ohne Vorschau, nach 30 Sekunden geleert). Passwortfelder bleiben außen vor, sehr große Auswahlen und der
   Browser behalten den üblichen Weg. Ein offenes „Rückgängig“ wird nicht vom Hinweis verdrängt. */
function selectionCopy(ev) {
  const n = window.ChiffreNative;
  if (!n || typeof n.copyText !== "function") return;
  const a = document.activeElement;
  const field = a && (a.tagName === "TEXTAREA" || a.tagName === "INPUT") ? a : null;
  if (field && String(field.type).toLowerCase() === "password") return;
  let text = "", s = 0, e = 0;
  if (field) {
    try { s = field.selectionStart; e = field.selectionEnd; } catch (x) { s = e = null; }
    if (typeof s === "number" && typeof e === "number" && e > s) text = field.value.slice(s, e);
  }
  const inField = !!text;
  if (!inField) { const sel = window.getSelection(); text = sel ? String(sel) : ""; }
  if (!text || text.length > 200000) return;
  try { n.copyText(text); } catch (x) { return; }
  ev.preventDefault();
  if (ev.type === "cut" && inField && !field.readOnly && !field.disabled) {
    let ok = false;
    try { ok = document.execCommand("delete"); } catch (x) {}
    if (!ok) { field.setRangeText("", s, e, "end"); field.dispatchEvent(new Event("input", { bubbles: true })); }
  }
  haptic("confirm");
  if (!undoFn) toast("Kopiert. Die Zwischenablage wird in 30 Sekunden geleert.");
}
document.addEventListener("copy", selectionCopy, true);
document.addEventListener("cut", selectionCopy, true);

// Eine laufende Serie (Erinnerung mit Wiederholung) läuft nicht ab: der Ablauf wandert mit, bis einen Tag nach dem nächsten Termin.
// Sonst landet die Notiz bei "Abgelaufen" (oder wird automatisch gelöscht), wenn man auf eine Erinnerung nicht gleich reagiert.
function seriesActive(n) { return !!n.repeat && hasRemind(n) && !n.remindDone && !n.done && !isNever(n); }
function keepSeries(now) {
  let changed = false;
  for (const n of notes) {
    if (!seriesActive(n) || n.expires > now + 60000) continue;
    const b = Number.isFinite(n.rbase) ? n.rbase : n.remind;
    let t = n.remind;
    for (let k = 0; k < 2000 && t <= now; k++) t = repeatNext(b, n.repeat, t);
    n.expires = Math.max(n.expires, t + DAY);
    changed = true;
  }
  if (changed) persist().catch(() => toast("Speichern fehlgeschlagen."));
}
function purgeAuto(now) {
  const due = notes.filter(n => autoDel(n) && n.expires <= now);
  if (!due.length) return;
  notes = notes.filter(n => !(autoDel(n) && n.expires <= now));
  if (openId && !notes.some(n => n.id === openId)) openId = null;
  if (readId && !notes.some(n => n.id === readId)) readId = null;
  if (armedId && !notes.some(n => n.id === armedId)) armedId = null;
  persist().then(() => pruneEditDrafts(), () => toast("Speichern fehlgeschlagen."));   // Entwürfe gehen erst, wenn das Löschen abgelegt ist (seit 1.45.93)
  scheduleGc();
  toast(due.length === 1 ? tr("1 Notiz wurde automatisch gelöscht") : tr("{n} Notizen wurden automatisch gelöscht", { n: due.length }));
}

/* Lese-und-weg: eine Notiz löscht sich nach dem ersten Schließen oder eine Stunde nach dem ersten Öffnen */
const BURN_MS = 3600000;
function cleanBurn(v) { return v === "close" || v === "hour" ? v : ""; }
function burnMode(n) { return cleanBurn(n && n.burn); }
// Gesperrt löscht nie von selbst (seit 1.45.93): weder nach Ablauf noch als Lese-und-weg. Nach Ablauf fragt Chiffre wie bei
// jeder Notiz. Nur Tresor löschen, Panikcode und Löschen nach Fehlversuchen löschen alles, auch Gesperrtes.
function autoDel(n) { return !!n && n.auto === true && !n.locked; }
function burnLive(n) { return !!burnMode(n) && !n.locked; }
function burnTime(t) { return new Date(t).toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" }); }
function burnText(n) {
  if (burnMode(n) === "close") return tr("Diese Notiz wird gelöscht, sobald du sie schließt.");
  if (burnMode(n) === "hour") return n.burnOpened ? tr("Diese Notiz wird um {t} Uhr gelöscht (1 Stunde nach dem ersten Öffnen).", { t: burnTime(n.burnOpened + BURN_MS) }) : tr("Diese Notiz wird 1 Stunde nach dem ersten Öffnen gelöscht.");
  return "";
}
function purgeBurn(now) {
  const cur = openId || readId;
  let dirty = false;
  const o = cur && notes.find(x => x.id === cur);
  if (o && burnLive(o) && !o.burnOpened) { o.burnOpened = now; dirty = true; }   // das erste Öffnen startet den Zähler
  const due = notes.filter(n => n.id !== cur && burnLive(n) && n.burnOpened && (n.burn === "close" || n.burnOpened + BURN_MS <= now));
  if (due.length) {
    notes = notes.filter(n => !due.includes(n));
    if (armedId && !notes.some(n => n.id === armedId)) armedId = null;
    selected.forEach(id => { if (!notes.some(n => n.id === id)) selected.delete(id); });
    dirty = true;
  }
  if (dirty) { persist().then(() => pruneEditDrafts(), () => toast("Speichern fehlgeschlagen.")); if (due.length) scheduleGc(); }
  if (due.length) toast(due.length === 1 ? tr("Eine Lese-und-weg-Notiz wurde gelöscht") : tr("{n} Lese-und-weg-Notizen wurden gelöscht", { n: due.length }));
}
function burnConfirm(mode, apply) {
  openActions(tr("Nach dem Lesen löschen"), [], () => h("div", { class: "act-body" },
    h("p", { class: "warnbox" }, mode === "close" ? tr("Sobald du die Notiz nach dem ersten Öffnen wieder schließt, ist sie gelöscht. Das gilt auch, wenn sich Chiffre zwischendurch sperrt.") : tr("Eine Stunde nach dem ersten Öffnen wird die Notiz gelöscht. Ist Chiffre dann gesperrt, geschieht es beim nächsten Entsperren.")),
    h("p", { class: "sublabel", style: "margin-top:10px" }, tr("Ehrlich gesagt: Ältere Sicherungsdateien enthalten die Notiz weiter. Das Löschen ist kein forensisches Überschreiben des Speichers.")),
    h("div", { class: "row", style: "margin-top:12px" },
      h("button", { class: "btn primary", type: "button", onclick: () => { closeActions(); apply(); } }, tr("Einschalten")),
      h("button", { class: "btn", type: "button", onclick: () => closeActions() }, tr("Abbrechen")))));
}
function burnChips(box, cur, onPick) {
  box.replaceChildren(...[["", "Aus"], ["close", "Nach dem Schließen"], ["hour", "Nach 1 Stunde"]].map(([v, l]) =>
    h("button", { class: "chip", type: "button", "aria-pressed": String(cur === v), onclick: () => { if (v === cur) return; if (!v) onPick(v); else burnConfirm(v, () => onPick(v)); } }, tr(l))));
}
function burnSection(get, set, reopen) {   // gehört ins Fenster "Ablauf ändern": nach der Rückfrage öffnet es sich mit der neuen Wahl wieder
  const box = h("div", { class: "chips", role: "group", "aria-label": tr("Nach dem Lesen löschen") });
  burnChips(box, get(), v => { set(v); reopen(); });
  return h("div", { style: "margin-top:16px" }, h("p", { class: "sublabel", style: "margin-bottom:8px" }, tr("Oder nach dem Lesen löschen")), box,
    h("p", { class: "sublabel", style: "margin-top:8px" }, burnHintText(get()) || tr("Die Notiz bleibt, bis sie abläuft oder du sie löschst.")));
}
function burnHintText(v) { return v === "close" ? tr("Die Notiz wird gelöscht, sobald du sie nach dem ersten Öffnen schließt.") : v === "hour" ? tr("Die Notiz wird 1 Stunde nach dem ersten Öffnen gelöscht.") : ""; }
function burnGate(n, go) {   // ein Tipp aus Versehen soll keine Lese-und-weg-Notiz verbrennen
  if (!burnLive(n) || n.burnOpened) { go(); return; }
  openActions(tr("Lese-und-weg-Notiz"), [], () => h("div", { class: "act-body" },
    h("p", { class: "warnbox" }, burnText(n)),
    h("div", { class: "row", style: "margin-top:12px" },
      h("button", { class: "btn primary", type: "button", onclick: () => { closeActions(); go(); } }, tr("Jetzt öffnen")),
      h("button", { class: "btn", type: "button", onclick: () => closeActions() }, tr("Abbrechen")))));
}

/* Sortierung: Angeheftete stehen immer oben */
function sortMode() {
  try { const v = localStorage.getItem("chiffre.sort"); if (v === "expiry" || v === "alpha") return v; } catch (e) {}
  return "edited";
}
function setSort(mode) {
  try { if (mode === "expiry" || mode === "alpha") localStorage.setItem("chiffre.sort", mode); else localStorage.removeItem("chiffre.sort"); } catch (e) {}
  refreshThemeButtons();
  try { refreshSetSums(); } catch (e) {}   // die Kurzinfo unter "Notizenliste" gleich mitziehen
  if (key) render();
}
function noteCompare(a, b) {
  const dn = (a.done === true) - (b.done === true);   // Erledigte stehen immer ganz unten
  if (dn) return dn;
  const pin = (b.pinned === true) - (a.pinned === true);
  if (pin) return pin;
  const sk = (a.sink > 0) - (b.sink > 0);   // abgepinnte Notizen stehen ganz unten, die zuletzt abgepinnte ganz am Ende
  if (sk) return sk;
  if (a.sink > 0 && b.sink > 0 && a.sink !== b.sink) return a.sink - b.sink;
  const m = sortMode();
  if (m === "edited") return Math.max(b.edited || 0, b.created) - Math.max(a.edited || 0, a.created) || a.expires - b.expires;
  if (m === "alpha") {
    const ka = alphaKey(a), kb = alphaKey(b);
    if (!ka !== !kb) return ka ? -1 : 1;   // Notizen ohne Text (nur Bild oder Zeichnung) ans Ende statt an den Anfang
    return alphaCollator().compare(ka, kb) || Math.max(b.edited || 0, b.created) - Math.max(a.edited || 0, a.created);
  }
  return a.expires - b.expires;
}
/* A–Z (nur in Erweitert einstellbar): nach dem Titel, ohne Titel nach dem Anfang des Textes. Ein Kästchen, ein
   Aufzählungszeichen oder Leerzeichen vorn zählen nicht. Groß und klein gleich, Umlaute an ihrem Platz (Ä bei A),
   Zahlen natürlich (2 vor 10), nach den Regeln der eingestellten Sprache. */
let alphaColl = null, alphaCollLang = "";
function alphaCollator() {
  if (!alphaColl || alphaCollLang !== LANG) {
    alphaCollLang = LANG;
    try { alphaColl = new Intl.Collator(LANG === "en" ? "en" : "de", { numeric: true, sensitivity: "base" }); }
    catch (e) { alphaColl = { compare: (x, y) => (x < y ? -1 : x > y ? 1 : 0) }; }
  }
  return alphaColl;
}
const alphaKeys = new Map();
function alphaKey(n) {
  const t = n.text || "";
  let k = alphaKeys.get(t);
  if (k !== undefined) return k;
  const st = splitTitle(t);
  const line = (st.title || st.body.split("\n").find(x => x.trim()) || "").trim();
  k = line.replace(/^(\[[ xX]\]\s*|[-*•→]\s+)+/, "").trim().toLocaleLowerCase();
  if (alphaKeys.size > 5000) alphaKeys.clear();
  alphaKeys.set(t, k);
  return k;
}
/* Sanfte Bewegung: Karten gleiten an ihren neuen Platz, Bereiche klappen weich auf und zu.
   Wer in den Systemeinstellungen Animationen reduziert hat, bekommt alles sofort, ohne Bewegung. */
const EASE = "cubic-bezier(0.2, 0, 0, 1)";
const EASE_IN = "cubic-bezier(0.05, 0.7, 0.1, 1)", EASE_OUT = "cubic-bezier(0.3, 0, 0.8, 0.15)";   // Fenster: weich herein, zügig hinaus
/* Zurück sieht überall gleich aus (seit 1.46.1): Notiz, Einstellungen und ihre Unterseiten werden kleiner, gleiten zur Seite hinaus
   und blenden dabei aus, gleich lang und mit derselben Kurve, ob gewischt, per Pfeil oder mit der Zurück-Taste. Nach dem Wischen
   geht es aus der Wischlage weiter. Wie seit 1.45.91 gleiten nur Lage, Größe und Deckkraft (läuft ganz auf der Grafikseite);
   Kante, Schatten und Ecken stehen fest am Element (backExitLook) und bleiben bis zum Ende stehen. */
const BACK_MS = 400, BACK_EASE = "cubic-bezier(0.25, 0.1, 0.25, 1)";
const BACK_SHADOW = "0 0 0 1px color-mix(in srgb, var(--outline) 55%, transparent), 0 14px 40px rgba(0,0,0,0.38)";
function backExitFrames(from, dx) {
  return [{ transform: from || "none", opacity: 1, offset: 0 }, { opacity: 1, offset: 0.55 }, { transform: "translateX(" + Math.round(dx) + "px) scale(0.8)", opacity: 0, offset: 1 }];
}
function backExitLook(el, radius, shadow) { el._exiting = true; el.style.boxShadow = shadow || BACK_SHADOW; el.style.overflow = "hidden"; el.style.borderRadius = radius || ""; }
function backExitDone(el) { el._exiting = false; ["transform", "transition", "borderRadius", "overflow", "transformOrigin", "willChange", "boxShadow"].forEach(k => { el.style[k] = ""; }); }
function reducedMotion() { try { return matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } }
function notePositions() {
  const m = new Map();
  document.querySelectorAll("li.note:not(.slot-card)").forEach(li => {
    const r = li.getBoundingClientRect();
    if (r.width) m.set(li.dataset.id, { x: r.left + window.scrollX, y: r.top + window.scrollY, h: r.height });
  });
  m.sy = window.scrollY;   // Scrollstand beim Erfassen: verglichen wird später auf dem Bildschirm, nicht im Dokument
  return m;
}
function flipAnimate(before) {
  if (reducedMotion() || !before || !before.size || !document.documentElement.animate) return;
  const els = [...document.querySelectorAll("li.note:not(.slot-card)")];
  if (els.length > 80) return;
  for (const li of els) {
    const r = li.getBoundingClientRect();
    if (!r.width) continue;
    if (before.skip && before.skip.has(li.dataset.id)) continue;
    const o = before.get(li.dataset.id);
    if (!o) { li.animate([{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }], { duration: 220, easing: EASE }); continue; }
    const dx = o.x - (r.left + window.scrollX), dy = (o.y - before.sy) - r.top;   // Bildschirmkoordinaten: ein Scroll-Ausgleich lässt die Karte nicht schwimmen
    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) {
      // Kurze Wege: die Karte gleitet. Weite Wege (z. B. abgepinnt nach ganz unten): sie fliegt nicht quer über die anderen, sondern blendet am neuen Platz ein.
      if (Math.hypot(dx, dy) > Math.min(360, window.innerHeight * 0.45)) li.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, easing: EASE });
      else li.animate([{ transform: "translate(" + dx + "px," + dy + "px)" }, { transform: "none" }], { duration: 260, easing: EASE });
    }
    if (Math.abs(o.h - r.height) > 1) {
      const ha = li.animate([{ height: o.h + "px", overflow: "hidden" }, { height: r.height + "px", overflow: "hidden" }], { duration: 260, easing: EASE });
      ha.onfinish = ha.oncancel = () => layoutTiles();
    }
  }
}
/* Offene Notiz: blendet an ihrem Platz ein und wächst dabei leicht auf volle Größe (seit 1.45.94; vorher glitt sie von unten
   herein). Auf dem Handy zeigte die Grafik oft ein Bild, bevor die Bewegung bei ihr ankam, und die Notiz blitzte kurz auf. Deshalb
   ist ihr Ruheplatz während der Bewegung unsichtbar (Deckkraft 0): ein solches Bild zeigt einfach nichts. Am Ende kehrt die
   Deckkraft im selben Schritt zurück, in dem die Bewegung endet. Kurz und ohne Weg über den Bildschirm, passend zum ruhigen Stil.
   Die Diagnose schreibt Bild für Bild die Deckkraft mit (nur Zahlen, kein Inhalt). */
let slideSheet = null;   // die Notiz, die gerade erscheint
function slideInSheet(sheet) {
  const t0 = performance.now();
  sheet.style.opacity = "0";
  // 330 ms, weich anlaufend und auslaufend, von 95 % (220 ms wirkten auf dem Handy zu schnell)
  const a = sheet.animate([{ opacity: 0, transform: "scale(0.95)" }, { opacity: 1, transform: "none" }], { duration: 330, easing: "cubic-bezier(0.4, 0, 0.2, 1)", fill: "forwards" });
  let done = false;
  const end = () => {   // Ende, Abbruch, Schließen, Zurückwischen: alles in einem Schritt zurück
    if (done) return; done = true;
    if (slideSheet === sheet) slideSheet = null;
    sheet._slideEnd = null;
    if (sheet.style.opacity === "0") sheet.style.opacity = "";
    try { a.cancel(); } catch (e) {}
  };
  sheet._slideEnd = end; slideSheet = sheet;
  a.onfinish = end; a.oncancel = end;
  setTimeout(end, 1500);   // Sicherheitsnetz: nie unsichtbar stehen bleiben
  const os = [];
  let last = t0, gap = 0, back = 0, prevO = -1, st = null, stAt = 0, stChange = 0;
  const f = () => {
    const t = performance.now(); gap = Math.max(gap, t - last); last = t;
    if (a.startTime !== null && st === null) { st = a.startTime; stAt = t - t0; } else if (a.startTime !== null && Math.abs(a.startTime - st) > 0.5) { stChange++; st = a.startTime; }
    let o = 1; try { o = sheet.isConnected ? +getComputedStyle(sheet).opacity : 1; } catch (e) {}
    if (o < prevO - 0.01) back++;
    prevO = o; if (os.length < 30) os.push(Math.round(o * 100));
    if (!done && t - t0 < 600) requestAnimationFrame(f);
    else diag("oeffnen-bilder", os.length + " bilder, startzeit nach " + (stAt ? Math.round(stAt) + "ms" : "-") + (stChange ? " gewechselt " + stChange : "") + ", groesste luecke " + Math.round(gap) + "ms, rueckwaerts " + back + ", deckkraft " + os.join(" "));
  };
  requestAnimationFrame(f);
}
// Ändert sich etwas an Karten (auf-/zuklappen), gleiten sie vom alten zum neuen Platz.
function smoothly(change) {
  const before = reducedMotion() ? null : notePositions();
  change();
  flipAnimate(before);
}
// Ein Bereich außerhalb der Karten (Schreiben-Seite) wird weich ein- oder ausgeblendet.
function slideToggle(el, show, done) {
  if (reducedMotion() || !el.animate) { el.hidden = !show; if (done) done(); return; }
  if (show) {
    el.hidden = false;
    const hgt = el.offsetHeight;
    el.animate([{ height: "0px", opacity: 0, overflow: "hidden" }, { height: hgt + "px", opacity: 1, overflow: "hidden" }], { duration: 300, easing: EASE });
    if (done) done();
  } else {
    const hgt = el.offsetHeight;
    const a = el.animate([{ height: hgt + "px", opacity: 1, overflow: "hidden" }, { height: "0px", opacity: 0, overflow: "hidden" }], { duration: 200, easing: EASE });
    a.onfinish = () => { el.hidden = true; if (done) done(); };
  }
}
let searchQ = ""; // nur im Arbeitsspeicher, nie gespeichert
let lastOpenId = null, followTop = false;
/* Karten wiederverwenden (seit 1.45.89): Beim Öffnen oder Schließen einer Notiz ändert sich meist nur eine Karte. Statt die
   ganze Liste neu zu bauen (bei 100 Notizen mehrere Bilder lang Stillstand, gerade wenn die Animation startet), bleibt jede
   geschlossene Karte stehen, deren Inhalt gleich geblieben ist. Gleich heißt: dieselbe Notiz (dasselbe Objekt, gleicher
   Inhalt), dieselbe Zeitanzeige und dieselben Einstellungen, die eine Karte beeinflussen. Offene Notizen werden immer neu
   gebaut. Sperren und Tresor löschen vergessen alle Karten. */
let cardCache = new Map(), cardNext = null, cardGlobal = "";
function cardGlobalSig(now) {
  return [LANG, searchTerm(), tagQ, sortMode(), viewMode(), focusOn(), advMode(), tapMode(), reducedMotion(),
    armedId || "", [...selected].sort().join(","), new Date(now).toDateString()].join("\u0001");
}
function cardSig(n, now, expired) {
  const st = status(n, now);
  return [expired ? 1 : 0, st.text, st.cls, Math.round(st.frac * 100), isDue(n, now) ? 1 : 0, isSoon(n, now) ? 1 : 0,
    Math.ceil(ringFrac(n, now) * RING_N - 1e-9), liveLinks(n).length, JSON.stringify(n)].join("\u0001");   // Erinnerungstext: Zeitpunkt (in n) und Tag (oben) genügen
}
function cardFor(n, now, expired) {
  if (n.id === openId || n.id === readId || !cardNext) return noteCard(n, now, expired);
  const sig = cardSig(n, now, expired), c = cardNext.get(n.id) || cardCache.get(n.id);
  const li = c && c.n === n && c.sig === sig && c.g === cardGlobal && !c.li.classList.contains("open") ? c.li : noteCard(n, now, expired);
  cardNext.set(n.id, { n, sig, g: cardGlobal, li });
  return li;
}
function forgetCards() { cardCache = new Map(); cardNext = null; }
// Liste angleichen statt neu befüllen: unveränderte Karten bleiben, wo sie sind (kein neues Layout für sie)
function syncList(ul, nodes) {
  let i = 0;
  for (const nd of nodes) {
    const cur = ul.children[i];
    if (cur !== nd) ul.insertBefore(nd, cur || null);
    i++;
  }
  while (ul.children.length > nodes.length) ul.lastElementChild.remove();
}
function render() {
  if (slideSheet && slideSheet.dataset.id !== (openId || readId) && slideSheet._slideEnd) slideSheet._slideEnd();   // zu oder eine andere geöffnet, bevor sie ganz da war
  // Der Entwurf gehört zum offenen Editor: wird er auf irgendeinem Weg geschlossen (außer durch Sperren), ist er erledigt
  if (editOpen && editOpen !== openId) { const was = editOpen; editOpen = null; if (key) dropEditDraft(was); }
  if (openId) editOpen = openId;
  applyCustomColors();
  setTimeout(checkBack, 0);
  for (const id of [...selected]) if (!notes.some(n => n.id === id)) selected.delete(id);
  // Über 80 Karten gleitet ohnehin nichts (flipAnimate): dann auch nicht vorher alle vermessen (seit 1.45.89)
  let flipBefore = reducedMotion() || document.querySelectorAll("li.note").length > 80 ? null : notePositions();
  const keepY = window.scrollY;
  const curId = openId || readId;
  const prevCur = lastOpenId;
  lastOpenId = curId;
  if (flipBefore) flipBefore.skip = new Set([prevCur, curId].filter(Boolean));   // die Karte, die gerade auf- oder zugeht, wird nicht verschoben
  if (curId && curId !== prevCur) flipBefore = null;   // eine Notiz geht auf: die Karten dahinter gleiten nicht (sah man durch die noch blasse Notiz als Springen, 1.45.94)
  const now = Date.now();
  keepSeries(now);
  purgeAuto(now);
  purgeBurn(now);
  pruneEditDrafts();
  cardGlobal = cardGlobalSig(now); cardNext = new Map();
  const sorted = notes.slice().sort(noteCompare);
  $("sortHint").textContent = tr({ expiry: tr("Angeheftet, dann bald ablaufend"), edited: tr("Angeheftet, dann zuletzt bearbeitet"), alpha: tr("Angeheftet, dann alphabetisch") }[sortMode()]);
  const allGone = sorted.filter(n => n.expires <= now);
  const allLive = sorted.filter(n => n.expires > now);
  refreshTags();
  refreshTagAdmin();
  const q = searchQ.trim().toLowerCase();
  const hit = n => (!q || n.text.toLowerCase().includes(q)) && (!tagQ || tagsOf(n.text).includes(tagQ));
  const gone = allGone.filter(hit), live = allLive.filter(hit);
  const nLive = allLive.filter(n => !n.done).length;
  $("count").textContent = tr("{n} aktiv", { n: nLive });
  const aH = document.querySelector("#activeSec .section-head h2");
  if (aH) aH.dataset.n = String(nLive);
  const dueAll = allLive.filter(n => isDue(n, now)).length;
  // Ein ruhiger Punkt statt einer Zahl: "da wartet etwas" (abgelaufen oder Erinnerung fällig). Die Anzahl steht nur für Bildschirmleser im Text.
  const waiting = allGone.length + dueAll;
  $("tabBadge").hidden = waiting === 0;
  $("tabNotes").setAttribute("aria-label", waiting ? tr("Notizen, {n} warten", { n: waiting }) : tr("Notizen"));
  const wb = $("wBadge");
  if (wb) { wb.hidden = waiting === 0; const wbk = $("wBack"); if (wb.hidden) wbk.removeAttribute("aria-label"); else wbk.setAttribute("aria-label", tr("Notizen, {n} warten", { n: waiting })); }   // sonst gilt die Aufschrift
  $("searchWrap").hidden = notes.length === 0;
  $("expiredSec").hidden = gone.length === 0;
  syncList($("expiredList"), gone.map(n => cardFor(n, now, true)));
  const dueL = live.filter(n => isDue(n, now)).sort((a, b) => a.remind - b.remind);
  const live2 = live.filter(n => !isDue(n, now));
  $("remindSec").hidden = dueL.length === 0;
  syncList($("remindList"), dueL.map(n => cardFor(n, now, false)));
  const soon = live2.filter(n => isSoon(n, now)).sort((a, b) => a.expires - b.expires);
  const rest = live2.filter(n => !isSoon(n, now));
  $("soonSec").hidden = soon.length === 0;
  syncList($("soonList"), soon.map(n => cardFor(n, now, false)));
  $("activeSec").hidden = rest.length === 0 && (soon.length > 0 || dueL.length > 0);
  syncList($("activeList"), (rest.length
    ? rest.map(n => cardFor(n, now, false))
    : [(q || tagQ || allGone.length)
        ? h("li", { class: "empty" }, h("span", null, (q || tagQ) ? (gone.length ? tr("Keine aktiven Treffer.") : tr("Keine Treffer.")) : tr("Keine aktiven Notizen.")),
            (q || tagQ) ? h("button", { class: "btn small empty-reset", type: "button", id: "filterReset", onclick: () => resetFilters() }, tr("Suche und Filter zurücksetzen")) : null)   // seit 1.45.97: ohne Hochscrollen alles wieder zeigen
        : emptyFirst()]));
  const aHead = $("activeSec").querySelector(".section-head h2");
  const fo = focusOn() && !q && !tagQ && notes.length > 0;
  document.body.classList.toggle("focusing", fo);
  if (aHead) { aHead.textContent = fo ? tr("Im Fokus") : tr("Aktiv"); if (fo) aHead.removeAttribute("data-n"); else if (q || tagQ) aHead.dataset.n = String(rest.filter(n => !n.done).length); }   // beim Suchen zählt der Kopf die Treffer, nicht alle aktiven
  if (fo) {
    const pick = focusPick(allLive, allGone, now);
    ["remindSec", "expiredSec", "soonSec"].forEach(id => { $(id).hidden = true; });
    // auch leeren: sonst steht eine fällige Notiz doppelt im DOM (versteckt unter "Erinnerung" und sichtbar im Fokus),
    // und Zurückwischen und Wegsinken griffen die unsichtbare Kopie
    ["remindList", "expiredList", "soonList"].forEach(id => $(id).replaceChildren());
    $("activeSec").hidden = false;
    $("sortHint").textContent = tr("{k} von {n} Notizen", { k: pick.length, n: notes.length });
    syncList($("activeList"), [...pick.map(([n, g]) => cardFor(n, now, g)),
      ...(pick.length ? [] : [h("li", { class: "focus-empty" }, tr("Gerade steht nichts an."))])]);
  }
  // Offene Notiz, die gerade in keiner sichtbaren Liste steht (über einen Verweis aus dem Fokus, einer Suche oder einem Etikett heraus geöffnet):
  // trotzdem anzeigen, sonst führt der Verweis ins Leere. Ihr Platzhalter landet am Ende der Liste, unsichtbar.
  if (curId) {
    const cn = notes.find(x => x.id === curId);
    const shown = [...document.querySelectorAll("ul li.note[data-id]")].some(li => li.dataset.id === curId && !li.closest("section[hidden]"));
    if (cn && !shown) {
      for (const li of document.querySelectorAll("ul li.note[data-id]")) if (li.dataset.id === curId) li.remove();   // keine versteckte Kopie stehen lassen
      $("activeSec").hidden = false;
      $("activeList").append(noteCard(cn, now, cn.expires <= now));
    }
  }
  // Umschalter "Heute im Fokus / Alle Notizen" oben in der Filterleiste: nie erst ans Ende einer langen Liste scrollen
  const fb = $("focusBar");
  if (fb) {
    fb.hidden = !(viewMode() === "focus" && !q && !tagQ && notes.length > 0);
    fb.querySelectorAll(".chip").forEach(b => b.setAttribute("aria-pressed", String((b.dataset.f === "all") === focusAll)));
    placeFocusThumb();
  }
  // Offene Notiz: in der Liste bleibt ein unsichtbarer Platzhalter in Höhe der geschlossenen Karte, damit nichts springt.
  // Beim Zurück zeigt er die Karte (noteSlotPeek, seit 1.46.1), so steht hinter der Notiz die vollständige Liste.
  document.querySelectorAll("ul li.note.open").forEach(li => {
    const n = notes.find(x => x.id === li.dataset.id); if (!n) return;
    const probe = noteCard(n, now, li.classList.contains("expired"), true);
    li.before(probe);
    const ph = h("li", { class: "ghost", "aria-hidden": "true" });
    ph.style.height = probe.getBoundingClientRect().height + "px";
    probe.replaceWith(ph);
  });
  layoutTiles();
  if (followTop) window.scrollTo({ top: 0, behavior: reducedMotion() ? "auto" : "smooth" });   // bearbeitete Notiz steht jetzt oben: Ansicht folgt ihr
  else if (window.scrollY !== keepY && $("pageNotes") && !$("pageNotes").hidden) window.scrollTo(0, keepY);
  followTop = false;
  flipAnimate(flipBefore);
  const sheet = openSheet();   // nie das Abbild, das gerade wegsinkt
  if (sheet && curId && curId !== prevCur && !reducedMotion() && sheet.animate) slideInSheet(sheet);   // die Seite gleitet von unten herein
  syncExpiry();
  refreshBackupHint();
  renderSig = timeSig(Date.now());
  if (cardNext) { cardCache = cardNext; cardNext = null; }   // nur Karten, die gerade angezeigt werden, merken
}

/* Aktionen */
let newColor = "";
let newBurn = "";
function refreshMore() {
  const parts = [];
  if (newColor) parts.push(colorName(newColor));
  $("remindHint").hidden = !$("remindNew").value;
  buildRemindChips($("remindChips"), $("remindNew"), null, $("remindField"));
  if ($("pinNew").checked) parts.push(tr("Angeheftet"));
  if (!$("autoWrap").hidden && $("autoNew").checked) parts.push(tr("Löscht automatisch"));
  $("burnWrap").hidden = !advMode();
  if (!$("burnWrap").hidden) { burnChips($("burnChips"), newBurn, v => { newBurn = v; refreshMore(); }); $("burnHint").textContent = burnHintText(newBurn); if (newBurn) parts.push(tr("Lese-und-weg")); }
  $("moreSum").textContent = parts.length ? parts.join(" · ") : tr("Farbe · Anheften · Auto-Löschen");
  refreshWriterUI();
}
function buildNewColor() {
  $("colorNew").replaceWith(Object.assign(colorPicker(newColor, c => { newColor = c; refreshMore(); }, tr("Farbe der neuen Notiz")), { id: "colorNew" }));
}
function setNewColor(c) {
  newColor = cleanColor(c);
  const pgw = $("pageWrite"); if (pgw) { if (newColor) pgw.dataset.c = newColor; else delete pgw.dataset.c; }   // die Schreiben-Seite färbt sich sofort
  document.querySelectorAll("#colorNew .sw").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.c === newColor)));
  refreshMore();
}
let adding = false;
async function addNote() {   // ein zweiter Tipp während des Speicherns legt keine zweite Notiz an
  if (adding) return;
  adding = true;
  clearTimeout(saveBusyT); saveBusyT = setTimeout(() => setSaveBusy(true), SAVE_BUSY_MS);
  try { await addNoteNow(); } finally { adding = false; setSaveBusy(false); }
}
/* Dauert das Speichern spürbar (viele Bilder, eine PDF mit vielen Seiten), zeigt der Knopf nach SAVE_BUSY_MS „Speichert …“.
   Darunter passiert nichts, damit schnelles Speichern nicht flackert. Sperren beendet die Anzeige sofort. */
const SAVE_BUSY_MS = 150;
var saveBusyT = 0;   // var: lock() darf setSaveBusy schon aufrufen, bevor diese Zeile beim Start gelaufen ist
function setSaveBusy(on) {
  clearTimeout(saveBusyT); saveBusyT = 0;
  for (const id of ["addBtn", "wSave"]) { const b = $(id); if (b) busyVeil(b, on); }
}
/* Anzeige auf einem einzelnen Knopf: Schleier mit Ring und „Speichert …“ über der Beschriftung, der Knopf behält seine Größe */
function busyVeil(b, on) {
  const veil = b.querySelector(".busy-veil");
  if (!on) { if (veil) veil.remove(); b.classList.remove("busy"); b.removeAttribute("aria-busy"); return; }
  if (veil || !key) return;
  const label = h("span", { class: "busy-label" }, tr("Speichert …"));
  const v = h("span", { class: "busy-veil", "aria-hidden": "true" }, h("span", { class: "busy-ring" }), label);
  b.classList.add("busy"); if (!b.closest("[aria-hidden='true']")) b.setAttribute("aria-busy", "true"); b.append(v);
  // Passt der Text nicht mit Luft zum Rand (schmaler Knopf oben), nur der Ring: Der Knopf wird nicht breiter
  const br = b.getBoundingClientRect(), rr = v.firstChild.getBoundingClientRect(), lr = label.getBoundingClientRect();
  if (br.width && (rr.left < br.left + 12 || lr.right > br.right - 12)) label.hidden = true;
}
/* Dasselbe beim Speichern einer bestehenden Notiz (Knopf „Speichern“ oben, Zurück, Auge, Ablauf ändern). Die Anzeige
   steht auf dem Knopf der Notiz und auf dem Abbild, das beim Speichern über ihr liegt und danach wegsinkt. */
var editBusyT = 0, editBusyEls = null;
function setEditBusy(els) {
  clearTimeout(editBusyT); editBusyT = 0;
  (editBusyEls || []).forEach(b => busyVeil(b, false)); editBusyEls = null;
  if (!els || !els.length) return;
  editBusyEls = els;
  editBusyT = setTimeout(() => { editBusyT = 0; (editBusyEls || []).forEach(b => busyVeil(b, true)); }, SAVE_BUSY_MS);
}
async function addNoteNow() {
  diag("addNote", "start");
  const gen = lockGen;
  const text = joinTitle($("titleNew").value, $("composer").value).trim();
  if (!text && !newDraw && !newImgs.length) return;
  const now = Date.now();
  let expires;
  if (chosen.custom) {
    const v = $("customDate").value;
    if (!v) { toast("Bitte Datum und Uhrzeit wählen."); return; }
    expires = customExpiry(v);
    if (expires <= now) { toast("Die Zeit liegt in der Vergangenheit."); return; }
  } else if (chosen.never) expires = NEVER;
  else expires = now + Math.round(chosen.days * DAY);
  const remind = fromLocalInput($("remindNew").value);
  if ($("remindNew").value && remind <= now) { toast("Die Erinnerung liegt in der Vergangenheit."); return; }
  const fresh = { id: uid(), text, created: now, expires, auto: !chosen.never && $("autoNew").checked, color: newColor, pinned: $("pinNew").checked };
  if (advMode() && cleanBurn(newBurn)) fresh.burn = newBurn;
  if (remind) { fresh.remind = remind; const rp = cleanRepeat(newRepeat); if (rp) { fresh.repeat = rp; fresh.rbase = remind; } }
  const shifted = guardExpiry(fresh);
  if (newDraw) fresh.draw = newDraw;
  if (newLinks.length) { const sl = syncLinks(fresh.text, newLinks, fresh.id); fresh.text = sl.text; if (sl.links.length) fresh.links = sl.links; }
  if (newImgs.length) {
    try { fresh.img = await commitImages(newImgs); } catch (e) { toast("Speichern fehlgeschlagen."); return; }
    if (gen !== lockGen || !key) return;   // inzwischen gesperrt: die Notiz nicht in den geleerten Speicher legen
    const pdfs = cleanPdf(pdfOfList(newImgs), fresh.img); if (pdfs.length) fresh.pdf = pdfs;
  }
  notes.push(fresh);
  imgBusy++;
  try { await persist(); } catch (e) { notes = notes.filter(x => x !== fresh); toast("Speichern fehlgeschlagen."); return; } finally { imgBusy--; }   // Text, Bilder und Entwurf bleiben im Editor
  dropDraft();   // aus dem Entwurf ist eine Notiz geworden
  diag("addNote", "abgelegt");
  newLinks = []; refreshNewLinks();
  $("composer").value = ""; $("titleNew").value = ""; newDraw = null; revokeUrls(newImgs); newImgs = []; refreshNewDraw();
  $("autoNew").checked = false;
  $("pinNew").checked = false;
  newBurn = "";
  resetRemindUI();
  setNewColor("");
  $("addBtn").disabled = true;
  if (writerHist) writerHist.reset();
  diag("addNote", "Eingabe geleert");
  render();
  showPage("notes");
  toast(shifted ? "Gespeichert. Der Ablauf wurde hinter die Erinnerung gelegt." : "Verschlüsselt gespeichert");
}
async function extend(id, days) {
  const n = notes.find(x => x.id === id); if (!n) return;
  const now = Date.now(), was = noteCopy(n);
  n.created = now; n.expires = now + Math.round(days * DAY); n.edited = now; delete n.sink; guardExpiry(n);
  openId = null; readId = null; armedId = null;
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  followTop = sortMode() === "edited"; render();
  toast(tr("Läuft ab am {date}", { date: expWhen(n.expires) }));
}
async function setExpiryAt(id, ts) {   // eigene Ablaufzeit (Datum und Uhrzeit) für eine bestehende Notiz
  const n = notes.find(x => x.id === id); if (!n || !(ts > Date.now())) return;
  const now = Date.now(), was = noteCopy(n);
  n.created = now; n.expires = ts; n.edited = now; delete n.sink; const moved = guardExpiry(n);
  openId = null; readId = null; armedId = null;
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  followTop = sortMode() === "edited"; render();
  toast(tr(moved ? "Läuft ab am {date} (nach der Erinnerung)" : "Läuft ab am {date}", { date: expWhen(n.expires) }));
}
async function setNever(id) {
  const n = notes.find(x => x.id === id); if (!n) return;
  const was = noteCopy(n);
  n.expires = NEVER; n.auto = false; n.edited = Date.now(); delete n.sink;
  openId = null; readId = null; armedId = null;
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  followTop = sortMode() === "edited"; render();
  toast("Ohne Ablauf gesetzt");
}
/* Die bisherige Fassung merken, bevor sich der Text ändert. Kurz hintereinander gespeicherte Änderungen zählen als eine. */
function pushHist(n, force) {
  if (burnMode(n) || typeof n.text !== "string" || n.text.length > HIST_TEXT_MAX) return;
  const now = Date.now(), hist = cleanHist(n.hist);
  if (!force && hist.length && now - hist[0].at < HIST_GAP) return;
  hist.unshift({ t: n.edited || n.created || now, at: now, text: n.text });
  n.hist = hist.slice(0, HIST_MAX);
}
async function restoreHist(id, i) {
  const n = notes.find(x => x.id === id); if (!n) return;
  if (n.locked) { toast("Notiz ist gesperrt. Zum Bearbeiten erst entsperren (Schloss unten in der Notiz)."); return; }
  const hist = cleanHist(n.hist), v = hist[i]; if (!v) return;
  const before = { text: n.text, hist: n.hist, edited: n.edited };
  hist.splice(i, 1);
  n.hist = hist; pushHist(n, true);   // die aktuelle Fassung geht nicht verloren
  n.text = v.text; if (n.ck) ckSync(n, n.text.split("\n"));
  n.edited = Date.now(); delete n.sink;
  try { await persist(); } catch (e) { Object.assign(n, before); toast("Speichern fehlgeschlagen."); return; }
  openId = null; readId = id; armedId = null;
  render();
  toast("Fassung wiederhergestellt");
}
async function clearHist(id) {
  const n = notes.find(x => x.id === id); if (!n || !n.hist) return;
  const old = n.hist; delete n.hist;
  try { await persist(); } catch (e) { n.hist = old; toast("Speichern fehlgeschlagen."); return; }
  render(); toast("Verlauf gelöscht");
}
function histPlain(t) { return t.replace(/^(\s*)#{1,3}\s+/m, "$1"); }   // Titelzeile ohne Raute
function histWhen(ts) { return new Date(ts).toLocaleString(locale(), { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }); }
function histPanel(n) {
  const box = h("div", { class: "act-body hist" });
  const list = () => {
    const hist = cleanHist((notes.find(x => x.id === n.id) || n).hist);
    box.replaceChildren(...hist.map((v, i) => h("button", { class: "hist-row", type: "button", onclick: () => show(i) },
      h("span", { class: "hist-when" }, histWhen(v.t)), h("span", { class: "hist-snip" }, histPlain(v.text).replace(/\s+/g, " ").slice(0, 60)))),
      h("p", { class: "sublabel" }, tr("Chiffre merkt sich bis zu 5 frühere Fassungen, verschlüsselt wie die Notiz.")),
      h("div", { class: "row" }, h("button", { class: "btn small", type: "button", onclick: e => {
        const b = e.currentTarget;
        if (!b.dataset.armed) { b.dataset.armed = "1"; b.textContent = tr("Wirklich löschen"); return; }
        closeActions(); clearHist(n.id);
      } }, tr("Verlauf löschen"))));
  };
  const show = i => {
    const v = cleanHist((notes.find(x => x.id === n.id) || n).hist)[i]; if (!v) return list();
    box.replaceChildren(h("p", { class: "sublabel" }, histWhen(v.t)), h("div", { class: "hist-text" }, histPlain(v.text)),
      h("div", { class: "row" },
        h("button", { class: "btn small", type: "button", onclick: list }, tr("Zurück")),
        h("button", { class: "btn small primary", type: "button", onclick: () => { closeActions(); restoreHist(n.id, i); } }, tr("Wiederherstellen"))));
  };
  list();
  return box;
}
function histItem(n, li) {
  if (!cleanHist(n.hist).length || burnMode(n)) return null;
  return { icon: "history", label: tr("Frühere Fassungen"), panel: () => (li && li._dirty && li._dirty()) ? h("p", { class: "sublabel act-body" }, tr("Erst speichern, dann eine frühere Fassung wählen.")) : histPanel(n) };
}
/* Verweise auf andere Notizen: als grüne Knöpfe unter dem Text, nie im Text selbst. Gespeichert wird nur die Kennung,
   deshalb zeigt ein Verweis immer den aktuellen Titel. */
let readTrail = [];   // über Verweise geöffnete Notizen: Zurück führt zur vorigen
function noteLabel(t) {
  const sp = splitTitle(t.text || "");
  let l = sp.title.trim();
  if (!l) { const f = (sp.body.split("\n").find(x => x.trim()) || "").replace(/^\s*\[( |x|X)\]\s*/, "").trim(); l = f; }
  if (!l) return tr("Ohne Titel");
  l = l.replace(/→/g, "-");
  return l.length > 40 ? l.slice(0, 39) + "…" : l;
}
function openLinked(id) {
  if (!notes.some(x => x.id === id)) { toast("Diese Notiz gibt es nicht mehr."); return; }
  if (readId && readId !== id) readTrail.push(readId);
  openId = null; readId = id; armedId = null;
  render();
  try { window.scrollTo({ top: 0 }); } catch (e) {}
}
function backlinksRow(n) {
  const src = notes.filter(x => x.id !== n.id && cleanLinks(x.links, x.id).some(e => e.i === n.id));
  if (!src.length) return null;
  return h("div", { class: "note-xlinks back" }, h("span", { class: "sublabel" }, tr("Verlinkt von")),
    src.slice(0, 10).map(x => h("button", { class: "xlink", type: "button", onclick: () => openLinked(x.id) }, svgIcon("link"), h("span", null, noteLabel(x)))));
}
function liveLinks(n) { return cleanLinks(n.links, n.id).filter(e => notes.some(x => x.id === e.i)).map(e => e.i); }
function openLinkPicker(selfId, already, onPick) {
  if ((already || []).length >= LINK_MAX) { toast(tr("Höchstens {n} Verweise pro Notiz.", { n: LINK_MAX })); return; }
  openActions(tr("Notiz verlinken"), [], () => linkPickerBody(selfId, onPick));
}
/* Eintrag für das Plus-Menü: die Auswahl erscheint im selben Fenster, statt es zu schließen und neu zu öffnen */
function linkMenuItem(selfId, already, onPick) {
  if ((already || []).length >= LINK_MAX) return { icon: "link", label: tr("Notiz verlinken"), run: () => { toast(tr("Höchstens {n} Verweise pro Notiz.", { n: LINK_MAX })); } };
  return { icon: "link", label: tr("Notiz verlinken"), keepKb: true, panel: () => linkPickerBody(selfId, onPick) };
}
function linkPickerBody(selfId, onPick) {
  const now = Date.now();
  const cands = notes.filter(x => x.id !== selfId)
    .sort((a, b) => ((a.expires <= now) - (b.expires <= now)) || ((b.edited || b.created) - (a.edited || a.created)));
  const q = h("input", { type: "search", class: "link-q", placeholder: tr("Notizen durchsuchen"), "aria-label": tr("Notizen durchsuchen"), autocomplete: "off", autocapitalize: "off", autocorrect: "off", spellcheck: "false", enterkeyhint: "search" });
  const qClear = h("button", { class: "clear", type: "button", "aria-label": tr("Suche leeren"), hidden: true, onclick: () => { q.value = ""; fill(); q.focus(); } }, "×");
  const qWrap = h("div", { class: "search link-search" }, q, qClear);   // dieselbe Optik wie die Suche in der Notizliste
  const list = h("div", { class: "link-list" });
  const fill = () => {
    qClear.hidden = !q.value;
    const t = q.value.trim().toLowerCase();
    const hits = cands.filter(x => !t || x.text.toLowerCase().includes(t)).slice(0, 30);
    list.replaceChildren(...(hits.length ? hits.map(x => h("button", { class: "act-item link-item" + (x.expires <= now ? " old" : ""), type: "button",
      onclick: () => { closeActions(); onPick(x.id); } }, svgIcon("link"), h("span", null, noteLabel(x)), x.expires <= now ? h("span", { class: "sublabel" }, tr("Abgelaufen")) : null))
      : [h("p", { class: "sublabel" }, tr(cands.length ? "Keine Treffer." : "Es gibt noch keine andere Notiz."))]));
  };
  q.addEventListener("input", fill);
  fill();
  // Die Tastatur nur behalten, wenn sie schon offen ist: sonst schiebt sie das Fenster hoch
  // gleich im selben Takt (vor dem ersten Bild der Höhenbewegung): ein späterer Fokuswechsel ließ die Tastatur mitten im Gleiten umspringen
  if (keyboardUp()) queueMicrotask(() => { try { if (q.isConnected) q.focus({ preventScroll: true }); } catch (e) {} });
  return h("div", { class: "act-body" }, qWrap, list);
}
/* [[ beim Schreiben öffnet die Auswahl (nur im Modus Erweitert). Die beiden Klammern bleiben nicht stehen. */
function bindLinkTrigger(ta, pick) {
  ta.addEventListener("input", () => {
    if (!advMode()) return;
    const p = ta.selectionStart;
    if (p < 2 || ta.value.slice(p - 2, p) !== "[[") return;
    ta.value = ta.value.slice(0, p - 2) + ta.value.slice(p);
    try { ta.setSelectionRange(p - 2, p - 2); } catch (e) {}
    ta.dispatchEvent(new Event("input", { bubbles: true }));
    pick();
  });
}
async function saveEdit(id, text, auto, color, pinned, draw, imgs, remind, locked, repeat, burn, links) {
  const n = notes.find(x => x.id === id); if (!n) return;
  let t = text.trim();
  let syncedLinks;
  if (links !== undefined || n.links) { const sl = syncLinks(t, links !== undefined ? links : n.links, n.id); t = sl.text; syncedLinks = sl.links; }
  const dn = cleanDraw(draw);
  const list = imgs || imgListOf(n);
  if (!t && !dn && !list.length) { toast("Der Text darf nicht leer sein."); return; }
  if (remind > 0 && remind !== n.remind && remind <= Date.now()) { toast("Die Erinnerung liegt in der Vergangenheit."); return; }
  const was = noteCopy(n);
  imgBusy++;
  try {
    let ids;
    try { ids = await commitImages(list); } catch (e) { toast("Speichern fehlgeschlagen."); return; }
    if (!notes.some(x => x.id === id)) return;
    if (ids.length) n.img = ids; else delete n.img;
    const pdfs = cleanPdf(pdfOfList(list), ids); if (pdfs.length) n.pdf = pdfs; else delete n.pdf;
    if (dn) n.draw = dn; else delete n.draw;
    if (t !== n.text) pushHist(n);
    if (syncedLinks) { if (syncedLinks.length) n.links = syncedLinks; else delete n.links; }
    delete n.sink; n.edited = Date.now(); n.text = t; if (n.ck) ckSync(n, t.split("\n")); n.auto = auto === true && !isNever(n); n.color = cleanColor(color); n.pinned = pinned === true;
    if (locked === true) n.locked = true; else if (locked === false) delete n.locked;
    if (burn !== undefined && cleanBurn(burn) !== burnMode(n)) { if (cleanBurn(burn)) { n.burn = burn; delete n.hist; } else delete n.burn; delete n.burnOpened; }   // neue Wahl: der Zähler beginnt beim nächsten Öffnen
    if (remind !== undefined) {
      const old = n.remind;
      if (remind !== old) { if (remind > 0) { n.remind = remind; delete n.remindDone; } else { delete n.remind; delete n.remindDone; } }
      if (!(remind > 0)) { delete n.repeat; delete n.rbase; }
      else if (repeat !== undefined) {
        const r = cleanRepeat(repeat);
        if (!r) { delete n.repeat; delete n.rbase; }
        else { if (n.repeat !== r || remind !== old || !Number.isFinite(n.rbase)) n.rbase = n.remind; n.repeat = r; }
      }
    }
    guardExpiry(n);
    // Nicht abgelegt (seit 1.45.93): die Notiz bleibt beim alten Stand, der Editor mit allen Änderungen und der Entwurf bleiben offen
    try { await persist(); } catch (e) { noteBack(n, was); toast("Speichern fehlgeschlagen."); return false; }
    openId = null; readId = null;   // erst jetzt zu: vorher könnte ein Neuzeichnen den Editor mitten im Speichern schließen
    dropEditDraft(id);   // gespeichert: der Entwurf hat sich erledigt
  } finally { imgBusy--; }
  scheduleGc();
  followTop = sortMode() === "edited";
  render();
  toast("Gespeichert");
  return true;
}
async function onDelete(id) {
  if (armedId !== id) {
    armedId = id; clearTimeout(armTimer);
    armTimer = setTimeout(() => { armedId = null; render(); }, 4000);
    render(); return;
  }
  await removeNote(id, "Gelöscht");
}
async function setDone(id, v) {
  const n = notes.find(x => x.id === id); if (!n) return;
  if (v && seriesActive(n) && !n.locked) { dismissRemind(id, true); return; }   // Serie: nur dieser Termin ist erledigt, die nächste Erinnerung kommt
  // Gesperrt heißt: die Notiz selbst bleibt, wie sie ist (nur Checklistenpunkte lassen sich weiter abhaken)
  if (n.locked) { toast("Notiz ist gesperrt. Zum Erledigen erst entsperren (Schloss unten in der Notiz)."); return; }
  const prev = { done: n.done === true, edited: n.edited }, was = noteCopy(n);
  if (v) n.done = true; else { delete n.done; delete n.sink; n.edited = Date.now(); }
  haptic(v ? "confirm" : "tick");
  openId = null; readId = null; armedId = null;
  try { await persist(); } catch (e) { noteBack(n, was); render(); toast("Speichern fehlgeschlagen."); return; }
  followTop = !v && sortMode() === "edited";
  render();
  if (!v) { toast("Wieder offen"); return; }
  toastUndo(tr("Erledigt"), async () => {
    const m = notes.find(x => x.id === id);
    if (!key || !m) return;
    const mw = noteCopy(m);
    if (prev.done) m.done = true; else delete m.done;
    if (prev.edited) m.edited = prev.edited; else delete m.edited;
    try { await persist(); } catch (e) { noteBack(m, mw); render(); toast("Speichern fehlgeschlagen."); return; }
    render(); toast("Wieder offen");
  });
}
/* Mehrfachauswahl: langer Druck wählt aus, Tippen wählt weiter, die Leiste oben bietet Anheften, Farbe, Verlängern, Löschen */
const selected = new Set();
let selArmed = false, selArmTimer = 0;
const selecting = () => selected.size > 0;
function toggleSelect(id) {
  if (selected.has(id)) selected.delete(id); else selected.add(id);
  selArmed = false; refreshSelection();
}
function clearSelection() { if (!selected.size && !selArmed) return; selected.clear(); selArmed = false; refreshSelection(); }
function refreshSelection() {
  setTimeout(checkBack, 0);
  document.querySelectorAll("ul li.note[data-id]").forEach(li => li.classList.toggle("sel", selected.has(li.dataset.id)));
  document.body.classList.toggle("selecting", selected.size > 0);
  const bar = $("selBar"); if (!bar) return;
  bar.hidden = selected.size === 0;
  $("selCount").textContent = selArmed ? tr("Wirklich löschen") : tr("{n} ausgewählt", { n: selected.size });
  $("selDel").classList.toggle("armed", selArmed);
}
const selNotes = () => notes.filter(n => selected.has(n.id));
function selSkipText(skipped) { return skipped === 1 ? tr("1 gesperrte Notiz übersprungen") : tr("{n} gesperrte Notizen übersprungen", { n: skipped }); }
function selSkipNote(skipped) { if (skipped > 0) toast(selSkipText(skipped)); }
async function selSave(copies) {   // copies: [[Notiz, Kopie]] – scheitert das Ablegen, gehen sie auf den alten Stand (seit 1.45.93)
  try { await persist(); return true; } catch (e) { if (copies) { copies.forEach(([n, c]) => noteBack(n, c)); render(); } toast("Speichern fehlgeschlagen."); return false; }
}
const copiesOf = list => list.map(n => [n, noteCopy(n)]);
async function selPin() {
  const list = selNotes().filter(n => !n.locked), skipped = selected.size - list.length;
  if (!list.length) { selSkipNote(skipped); return; }
  const pin = list.some(n => !n.pinned);
  const prev = list.map(n => ({ id: n.id, pinned: n.pinned === true, sink: n.sink })), was = copiesOf(list);
  list.forEach(n => { if (pin) { n.pinned = true; delete n.sink; } else { n.pinned = false; n.sink = Date.now(); } });
  if (!await selSave(was)) return;
  selected.clear(); selArmed = false; render(); refreshSelection();
  toastUndo(tr(pin ? "Angeheftet ({n})" : "Nicht mehr angeheftet ({n})", { n: list.length }), async () => {
    const back = copiesOf(prev.map(p => notes.find(x => x.id === p.id)).filter(Boolean));
    prev.forEach(p => { const m = notes.find(x => x.id === p.id); if (!m) return; m.pinned = p.pinned; if (p.sink === undefined) delete m.sink; else m.sink = p.sink; });
    if (!await selSave(back)) return;
    render();
  });
}
function selColor() {
  openActions(tr("Farbe ändern"), [], () => h("div", { class: "act-body" }, colorPicker("", async c => {
    const list = selNotes().filter(n => !n.locked), skipped = selected.size - list.length, was = copiesOf(list);
    list.forEach(n => { n.color = cleanColor(c); });
    if (list.length && !await selSave(was)) return;
    render(); refreshSelection(); selSkipNote(skipped);
  }, tr("Farbe der Notiz"))));
}
function selExtend() {
  const apply = async (days, at) => {   // days: ab jetzt; at: eigene Zeit; beides leer: ohne Ablauf
    const all = selNotes(), list = all.filter(n => !n.locked), skipped = all.length - list.length, now = Date.now();   // gesperrt bleibt (seit 1.45.93)
    if (!list.length) { selSkipNote(skipped); return; }
    const prev = list.map(n => ({ id: n.id, created: n.created, expires: n.expires, auto: n.auto, edited: n.edited, sink: n.sink })), was = copiesOf(list);
    list.forEach(n => {
      if (days || at) { n.created = now; n.expires = at || now + Math.round(days * DAY); n.edited = now; delete n.sink; guardExpiry(n); }
      else { n.expires = NEVER; n.auto = false; n.edited = now; delete n.sink; }
    });
    if (!await selSave(was)) return;
    selected.clear(); selArmed = false; followTop = sortMode() === "edited"; render(); refreshSelection();
    toastUndo((days || at ? tr("Läuft ab am {date}", { date: expWhen(at || now + Math.round(days * DAY)) }) : tr("Ohne Ablauf gesetzt")) + (skipped > 0 ? ". " + selSkipText(skipped) : ""), async () => {
      const back = copiesOf(prev.map(p => notes.find(x => x.id === p.id)).filter(Boolean));
      prev.forEach(p => { const m = notes.find(x => x.id === p.id); if (!m) return; m.created = p.created; m.expires = p.expires; if (p.auto === undefined) delete m.auto; else m.auto = p.auto; if (p.edited === undefined) delete m.edited; else m.edited = p.edited; if (p.sink === undefined) delete m.sink; else m.sink = p.sink; });
      if (!await selSave(back)) return;
      render();
    });
  };
  openActions(tr("Ablauf ändern"), [], () => h("div", { class: "act-body" }, expiryChoices(null, (k, v) => { closeActions(); if (k === "days") apply(v); else if (k === "time") apply(0, v); else apply(0); })));
}
async function selDelete() {
  // Gesperrte Notizen werden übersprungen wie beim Anheften und bei der Farbe (seit 1.45.93). Sind nur gesperrte gewählt,
  // sagt schon der erste Tipp Bescheid.
  const pick = selNotes(), skipped = pick.filter(n => n.locked).length;
  if (pick.length && skipped === pick.length) { clearTimeout(selArmTimer); selArmed = false; refreshSelection(); selSkipNote(skipped); return; }
  if (!selArmed) {
    selArmed = true; refreshSelection(); clearTimeout(selArmTimer);
    selArmTimer = setTimeout(() => { selArmed = false; refreshSelection(); }, 4000);
    return;
  }
  clearTimeout(selArmTimer); selArmed = false;
  const gone = selNotes().filter(n => !n.locked), skip = selected.size - gone.length; if (!gone.length) { refreshSelection(); return; }
  const ids = new Set(gone.map(n => n.id)), gen = lockGen, before = notes;
  notes = notes.filter(n => !ids.has(n.id));
  if (!await selSave()) {   // nicht abgelegt: alle wieder an ihren Platz (gesperrt: nichts zurücklegen)
    if (gen === lockGen && key) { const now = new Set(notes), was = new Set(before); notes = before.filter(n => ids.has(n.id) || now.has(n)).concat(notes.filter(n => !was.has(n))); render(); }
    return;
  }
  selected.clear(); render(); refreshSelection(); scheduleGc();
  toastUndo((gone.length === 1 ? tr("Gelöscht") : tr("{n} Notizen gelöscht", { n: gone.length })) + (skip > 0 ? ". " + selSkipText(skip) : ""), async () => {
    if (!key) return;
    const back = gone.filter(g => !notes.some(x => x.id === g.id));
    notes = notes.concat(back);
    if (!await selSave()) { const b = new Set(back); notes = notes.filter(n => !b.has(n)); render(); return; }
    render(); toast("Wiederhergestellt");
  });
}
function initSelection() {
  const btn = (icon, label, fn, id) => h("button", { class: "btn icon", type: "button", id: id || null, "aria-label": tr(label), onclick: fn }, svgIcon(icon));
  const bar = h("div", { class: "selbar", id: "selBar", hidden: "" },
    btn("close", "Auswahl beenden", () => clearSelection()),
    h("span", { class: "sel-count", id: "selCount", "aria-live": "polite" }),
    btn("pin", "Oben anheften", () => { selArmed = false; refreshSelection(); selPin(); }),
    btn("palette", "Farbe ändern", () => { selArmed = false; refreshSelection(); selColor(); }),
    btn("hourglass", "Ablauf ändern", () => { selArmed = false; refreshSelection(); selExtend(); }),
    btn("trash", "Löschen", () => selDelete(), "selDel"),
    btn("more", "Mehr", () => { selArmed = false; refreshSelection(); openActions(tr("Mehr"), [
      { icon: "selall", label: tr("Alle auswählen"), run: () => { document.querySelectorAll("ul li.note[data-id]").forEach(li => selected.add(li.dataset.id)); refreshSelection(); } },
      { icon: "close", label: tr("Auswahl aufheben"), run: () => clearSelection() }
    ]); }));
  document.body.append(bar);
  refreshSelection();
}
async function removeNote(id, msg) {
  haptic("long");
  clearTimeout(armTimer); armedId = null;
  const at = notes.findIndex(x => x.id === id), gone = at >= 0 ? notes[at] : null, gen = lockGen;
  notes = notes.filter(x => x.id !== id);
  // Erst ablegen, dann schließen und aufräumen (seit 1.45.93): scheitert das Ablegen, kommt die Notiz an ihren Platz zurück,
  // ein offener Editor bleibt offen, Entwurf und Bilder bleiben. Vorher ging der Entwurf sofort, und die Bilder konnten
  // verschwinden, obwohl die Notiz nach einem Neustart wieder da war.
  try { await persist(); }
  catch (e) {
    if (gone && gen === lockGen && key && !notes.some(x => x.id === id)) {
      syncOpenEdit();   // was zuletzt getippt wurde, gehört in den Entwurf, bevor der Editor neu aufgebaut wird
      notes = notes.slice(); notes.splice(Math.min(at, notes.length), 0, gone);
    }
    render(); toast("Speichern fehlgeschlagen."); return;
  }
  openId = null; readId = null;
  dropEditDraft(id);
  render(); scheduleGc();
  if (!gone) { toast(msg); return; }
  toastUndo(tr(msg), async () => {
    if (!key || notes.some(x => x.id === gone.id)) return;
    notes = notes.concat([gone]);
    try { await persist(); } catch (e) { notes = notes.filter(x => x !== gone); render(); toast("Speichern fehlgeschlagen."); return; }
    render(); toast("Wiederhergestellt");
  });
}

/* Sicherungs-Erinnerung */
const BK_CHOICES = [0, 14, 28, 90]; // Tage, 0 = nie
function lsNum(k) { try { const v = Number(localStorage.getItem(k)); return v > 0 ? v : 0; } catch (e) { return 0; } }
function lsSet(k, v) { try { localStorage.setItem(k, String(v)); } catch (e) {} }
function lsDel(k) { try { localStorage.removeItem(k); } catch (e) {} }
function backupEveryDays() {
  let d = 28;
  try { const raw = localStorage.getItem("chiffre.backupEvery"); if (raw !== null && BK_CHOICES.includes(Number(raw))) d = Number(raw); } catch (e) {}
  return d;
}
/* Zwei Zeitpunkte (seit 1.45.85): chiffre.lastBackup ist die letzte vollständige Sicherung; nur markBackup() setzt ihn.
   Eine unvollständige Sicherung (beschädigte Bilder fehlen) merkt sich markPartial() getrennt, mit Zeitpunkt und den
   Kennungen der fehlenden Bilder (keine Titel). Sie überschreibt die letzte vollständige nie; eine spätere vollständige löscht sie. */
function lastBackupAt() { return lsNum("chiffre.lastBackup"); }
function markBackup() {
  lsSet("chiffre.lastBackup", Date.now()); lsDel("chiffre.bkSnooze"); lsDel("chiffre.bkPartial");
  refreshBackupHint(); refreshBackupInfo();
}
function markPartial(ids) {
  lsSet("chiffre.bkPartial", JSON.stringify({ t: Date.now(), ids: ids.filter(x => typeof x === "string") }));
  refreshBackupHint(); refreshBackupInfo();
}
function lastPartial() {   // { t, ids } der letzten unvollständigen Sicherung, falls sie neuer ist als die letzte vollständige; sonst null
  try {
    const o = JSON.parse(lsGet("chiffre.bkPartial") || "null");
    if (!o || !(o.t > 0) || !Array.isArray(o.ids) || o.t < lastBackupAt()) return null;
    return { t: o.t, ids: o.ids.filter(x => typeof x === "string") };
  } catch (e) { return null; }
}
function partialOpen() {   // beschädigte Bilder der letzten unvollständigen Sicherung, die noch in Notizen stecken
  const p = lastPartial(); if (!p || !key) return [];
  const have = new Set(imgsOf(notes));
  return p.ids.filter(id => have.has(id));
}
function resetBackupBase() { lsDel("chiffre.lastBackup"); lsDel("chiffre.bkSnooze"); lsDel("chiffre.bkPartial"); lsSet("chiffre.bkBase", Date.now()); }
function backupDue() {
  const d = backupEveryDays(), now = Date.now();
  if (d === 0 || !notes.length) return false;
  const base = lastBackupAt() || lsNum("chiffre.bkBase");
  if (!base) { lsSet("chiffre.bkBase", now); return false; } // erste Messung: ab jetzt zählen
  if (base > now + 300000) return false;
  if (now < lsNum("chiffre.bkSnooze")) return false;
  return now - base >= d * DAY;
}
function refreshBackupHint() {
  const dirDue = !!key && bkDirOverdue();
  const dirWarn = !!key && !dirDue && bkDirWarnIds().length > 0 && Date.now() >= lsNum("chiffre.bkSnooze");   // unvollständig: bis das Bild entfernt ist
  const due = !!key && (dirDue || dirWarn || backupDue());
  $("backupHint").hidden = !due;
  if (!due) return;
  if (dirDue) { $("backupHintText").textContent = tr("Sicherungsordner: ") + bkDirErrText(lsGet("chiffre.bkDirErr")); return; }
  if (dirWarn) { $("backupHintText").textContent = damagedText(bkDirWarnIds(), "dir"); return; }
  // fällig, aber die letzte Sicherung war nur wegen beschädigter Bilder unvollständig: neu sichern hilft nicht, das Bild muss weg
  const open = partialOpen();
  if (open.length) { $("backupHintText").textContent = damagedText(open, "last"); return; }
  const last = lastBackupAt();
  $("backupHintText").textContent = last
    ? tr("Deine letzte Sicherung war vor {x}. Geht das Handy verloren, sind ohne Sicherung alle Notizen weg.", { x: span(Date.now() - last) })
    : tr("Du hast noch keine Sicherung gespeichert. Geht das Handy verloren, sind ohne Sicherung alle Notizen weg.");
}
function refreshBackupInfo() {
  const last = lastBackupAt(), part = lastPartial();
  let sum;
  if (part) {   // ehrlich, ohne zu beunruhigen: die letzte war unvollständig, und wann die letzte vollständige war
    const n = part.ids.length, date = dateFmt.format(new Date(part.t));
    sum = tr("Letzte Sicherung: {date}, unvollständig.", { date });
    $("bkLast").textContent = sum + " " + tr(n === 1 ? "Ein beschädigtes Bild fehlt darin." : "{n} beschädigte Bilder fehlen darin.", { n }) + " "
      + (last ? tr("Letzte vollständige Sicherung: {date}.", { date: dateFmt.format(new Date(last)) }) : tr("Noch keine vollständige Sicherung."));
  } else {
    $("bkLast").textContent = sum = last
      ? tr("Letzte Sicherung: {date}.", { date: dateFmt.format(new Date(last)) })
      : tr("Noch keine Sicherung gespeichert.");
  }
  $("bkSel").value = String(backupEveryDays());
  { const d = backupEveryDays(), r = $("bkRemind"), l = $("bkRemindLbl");   // einfacher Modus: ein Schalter, der Abstand steht dabei
    if (r) r.checked = d > 0;
    if (l) l.textContent = tr("Ans Sichern erinnern") + " · " + tr(d === 14 ? "alle 2 Wochen" : d === 90 ? "alle 3 Monate" : "alle 4 Wochen"); }
  try { const e = $("sumBackup"); if (e) e.textContent = sum; } catch (e) {}   // Zusammenfassung zeigt den Stand gleich mit (kurz)
}

/* Speicherwarnung: nur bei echter Gefahr, ein ruhiger Hinweis beim Entsperren */
const STORE_LOW_MB = 200, VAULT_WARN_CHARS = 4000000;   // der WebView erlaubt rund 5 Millionen Zeichen im Tresor-Text
function storeLow() {
  const n = window.ChiffreNative;
  if (n && typeof n.freeSpaceMb === "function") {
    try { const mb = Number(n.freeSpaceMb()); if (mb >= 0 && mb < STORE_LOW_MB) return { kind: "device", mb }; } catch (e) {}
  }
  if (lsGet("chiffre.vault").length > VAULT_WARN_CHARS) return { kind: "vault" };
  return null;
}
function refreshStoreHint() {
  const low = key ? storeLow() : null;
  const snoozed = Date.now() < lsNum("chiffre.storeSnooze");
  $("storeHint").hidden = !low || snoozed;
  if (!low || snoozed) return;
  $("storeHintText").textContent = low.kind === "device"
    ? tr("Auf deinem Handy sind nur noch {mb} MB frei. Chiffre kann dann Notizen oder Bilder eventuell nicht mehr speichern.", { mb: low.mb })
    : tr("Der Tresor ist fast voll. Lösche alte Notizen, sonst lässt er sich bald nicht mehr speichern.");
}

/* Sicherungsordner (nur in der Android-Hülle): eine Datei, die beim Sperren überschrieben wird */
function lsGet(k) { try { return localStorage.getItem(k) || ""; } catch (e) { return ""; } }
function bkNative() { const n = window.ChiffreNative; return n && typeof n.writeBackupFile === "function" && typeof n.backupDirInfo === "function" ? n : null; }
function bkDirMode() { return lsGet("chiffre.bkDirMode") === "hand" ? "hand" : "lock"; }   // ältere Wahl "einmal am Tag" gilt als "beim Sperren"
function bkDirInfo() { const n = bkNative(); if (!n) return null; try { return JSON.parse(String(n.backupDirInfo())); } catch (e) { return { set: false }; } }
function bkDirErrText(code) {
  return ({
    away: tr("Der Ordner ist gerade nicht erreichbar. Stick oder Karte einstecken und auf „Jetzt sichern“ tippen."),
    perm: tr("Chiffre darf nicht mehr in den Ordner schreiben. Wähle den Ordner neu."),
    err: tr("Die Sicherung konnte nicht in den Ordner geschrieben werden."),
    big: tr("Die Sicherung ist zu groß. Entferne einige Bilder."),
    img: tr("Ein Bild ließ sich nicht lesen, deshalb wurde nichts in den Ordner geschrieben."),
    nopw: tr("Lege zuerst ein Sicherungspasswort fest.")
  })[code] || "";
}
async function vaultSig(raw) {
  const bytes = new TextEncoder().encode(raw === undefined ? lsGet(STORE_KEY) : raw);
  const d = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return Array.from(d, x => x.toString(16).padStart(2, "0")).join("");
}
/* Ordner-Sicherung (seit 1.45.85): Erst laufende Speichervorgänge abwarten, dann Tresor und Kennung vom selben Stand nehmen.
   Vorher konnte beim Sperren direkt nach dem Speichern der ältere Stand in die Datei kommen, die Kennung aber schon vom neueren;
   der Ordner galt dann als aktuell, obwohl die letzte Änderung fehlte. Die Kennung wird erst gesetzt, wenn die Sicherung vollständig
   ist und Android sie geschrieben und zurückgelesen hat; jeder Fehler löscht sie, damit der nächste Versuch nicht ausfällt.
   Wichtig: backupJob() muss vor dem ersten await laufen, weil lock() die Notizen gleich nach dem Aufruf leert. */
async function bkDirWrite(force) {
  const n = bkNative();
  if (!n || !lsGet("chiffre.bkDirSet")) return "none";
  if (noLock() && !nlBackupPw()) { lsSet("chiffre.bkDirErr", "nopw"); return "nopw"; }
  const job = backupJob(true), gen = wipeGen;
  const gone = () => gen !== wipeGen;   // inzwischen gelöscht: nichts schreiben, nichts vermerken
  const fail = code => { lsSet("chiffre.bkDirErr", code); lsDel("chiffre.bkDirSig"); return code; };
  const now = await vaultNow();
  if (gone()) return "none";
  if (!now.v) return fail("err");
  const sig = await vaultSig(now.raw);
  if (gone()) return "none";
  // Unvollständig (beschädigte Bilder) gilt nie als „schon gesichert“: dann wird bei jedem Sperren neu geprüft und geschrieben
  if (!force && lsGet("chiffre.bkDirSig") === sig && !lsGet("chiffre.bkDirErr") && !lsGet("chiffre.bkDirWarn")) return "same";
  let res; try { res = await job(now.v); } catch (e) { return gone() ? "none" : fail(e && e.code === "img" ? "img" : "err"); }
  if (gone()) return "none";
  if (!res) return fail("err");
  const body = JSON.stringify(res.v);
  if (body.length > BACKUP_MAX_CHARS) return fail("big");
  let r = "err"; try { r = String(n.writeBackupFile(body)); } catch (e) {}
  if (r !== "ok") return fail(r);
  lsSet("chiffre.bkDirLast", Date.now()); lsDel("chiffre.bkDirErr");
  // Nur eine vollständige Sicherung gilt als aktuell. Bei einer unvollständigen wird die Kennung gelöscht (Löschen scheitert nie
  // am vollen Speicher, Schreiben schon): Das nächste Sperren sichert dann sicher erneut, auch wenn die Warnung nicht gespeichert werden konnte.
  if (res.damaged.length) {
    lsDel("chiffre.bkDirSig");
    lsSet("chiffre.bkDirWarn", JSON.stringify(res.damaged));   // nur Bild-Kennungen, keine Titel
    markPartial(res.damaged);   // „Letzte Sicherung im Ordner“ zeigt trotzdem, dass geschrieben wurde
  } else {
    lsDel("chiffre.bkDirWarn");
    lsSet("chiffre.bkDirSig", sig);
    markBackup();
  }
  return res.damaged.length ? "part" : "ok";
}
function bkDirWarnIds() {   // beschädigte Bilder, die in der Sicherung im Ordner fehlen
  if (!bkNative() || !lsGet("chiffre.bkDirSet")) return [];
  try { const a = JSON.parse(lsGet("chiffre.bkDirWarn") || "[]"); return Array.isArray(a) ? a.filter(x => typeof x === "string") : []; } catch (e) { return []; }
}
function bkDirAuto() {   // beim Sperren; läuft, solange ein Ordner gewählt ist
  if (!key || !bkNative() || !lsGet("chiffre.bkDirSet")) return;
  if (bkDirMode() === "hand") return;
  bkDirWrite(false).then(() => { refreshBackupDir(); }).catch(() => {});
}
function bkDirOverdue() {   // ruhiger Hinweis erst, wenn die letzte Sicherung im Ordner über einen Tag her ist
  if (!bkNative() || !lsGet("chiffre.bkDirSet") || !lsGet("chiffre.bkDirErr") || bkDirMode() === "hand") return false;
  const now = Date.now(); if (now < lsNum("chiffre.bkSnooze")) return false;
  const last = lsNum("chiffre.bkDirLast");
  return !last || now - last > DAY;
}
function refreshBackupDir() {
  try { refreshGroups(); } catch (e) {}
  const n = bkNative(), wrap = $("bkDirWrap");
  wrap.hidden = !n || !advMode();
  if (!n) return;
  const info = bkDirInfo() || { set: false };
  if (info.set) lsSet("chiffre.bkDirSet", "1"); else { lsDel("chiffre.bkDirSet"); lsDel("chiffre.bkDirErr"); lsDel("chiffre.bkDirWarn"); }
  const last = lsNum("chiffre.bkDirLast");
  const when = last ? new Date(last).toLocaleString(locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
  const lines = [];
  if (!info.set) lines.push(tr("Kein Ordner gewählt."));
  else {
    lines.push(info.name ? tr("Ordner: {name}", { name: info.name }) : tr("Ordner gewählt."));
    lines.push(last ? tr("Letzte Sicherung im Ordner: {when}.", { when }) : tr("Noch nichts im Ordner gespeichert."));
    const code = info.state === "perm" ? "perm" : (lsGet("chiffre.bkDirErr") || (info.state === "away" ? "away" : ""));
    if (code) lines.push(bkDirErrText(code));
    const warn = bkDirWarnIds();
    if (warn.length) lines.push(damagedText(warn, "dir"));
  }
  $("bkDirState").replaceChildren(...lines.flatMap((t, i) => i ? [h("br"), t] : [t]));
  $("bkDirPick").textContent = tr(info.set ? "Ordner ändern" : "Ordner wählen");
  $("bkDirNow").hidden = !info.set; $("bkDirOff").hidden = !info.set; $("bkDirModeWrap").hidden = !info.set;
  $("bkDirMode").checked = bkDirMode() !== "hand";
}
async function onBkDirNow() {
  if (!key) return;
  const r = await bkDirWrite(true);
  refreshBackupDir(); refreshBackupHint();
  if (r === "part") { toast(damagedText(bkDirWarnIds(), "dir"), 9000); return; }
  toast(r === "ok" ? "Sicherung im Ordner gespeichert" : (bkDirErrText(r) || tr("Die Sicherung konnte nicht in den Ordner geschrieben werden.")));
}
function onBkDirOff() {
  const n = bkNative(); if (!n) return;
  try { n.clearBackupDir(); } catch (e) {}
  ["chiffre.bkDirSet", "chiffre.bkDirErr", "chiffre.bkDirLast", "chiffre.bkDirSig", "chiffre.bkDirWarn"].forEach(lsDel);
  refreshBackupDir(); refreshBackupHint();
  toast("Ordner entfernt. Die Datei im Ordner bleibt liegen.");
}

/* Löschen nach Fehlversuchen (nur auf Wunsch) */
const WIPE_CHOICES = [0, 5, 10, 20];
function wipeAfter() {
  try { const raw = localStorage.getItem("chiffre.wipeAfter"); if (raw !== null && WIPE_CHOICES.includes(Number(raw))) return Number(raw); } catch (e) {}
  return 0;
}
function failCount() { return lsNum("chiffre.fails"); }
/* Einfach: Was löschen kann, bleibt sichtbar, auch wenn es nur in Erweitert eingestellt wird */
function refreshAdvActive() {
  const el = $("advActive"); if (!el) return;
  const parts = [];
  if (!noLock() && wipeAfter() > 0) parts.push(tr("Löschen nach {n} Fehlversuchen", { n: wipeAfter() }));
  if (!noLock() && duressOn()) parts.push(tr("Zerstörungscode"));
  el.hidden = !parts.length;
  el.textContent = parts.length ? tr(parts.length > 1 ? "{x} sind an. Ändern unter Erweitert." : "{x} ist an. Ändern unter Erweitert.", { x: parts.join(" " + tr("und") + " ") }) : "";
}
function refreshWipeNote() {
  try { refreshAdvActive(); } catch (e) {}
  const n = wipeAfter();
  $("wipeSel").value = String(n);
  try { refreshGroups(); } catch (e) {}
  $("wipeNote").textContent = n === 0
    ? tr("Aus. Falsche Passwörter haben keine Folgen.")
    : tr("Nach {n} falschen Passwörtern in Folge wird der Tresor auf diesem Gerät gelöscht. Ein richtiges Passwort setzt den Zähler zurück.", { n });
}
function refreshLockNote() {
  const d = lockDelay();
  $("lockSel").value = String(d);
  $("lockNote").textContent = d === 0
    ? tr("Chiffre sperrt sich, sobald du die App verlässt. Das Auswählen einer Datei zählt nicht als Verlassen.")
    : tr("Chiffre sperrt sich, wenn du die App {x} lang nicht benutzt. Bildschirm aus zählt mit.", { x: tr(d === 60 ? "1 Minute" : "5 Minuten") });
}
function onWipeSel() {
  const n = Number($("wipeSel").value);
  if (n === 0) { lsSet("chiffre.wipeAfter", 0); lsDel("chiffre.fails"); refreshWipeNote(); $("wipeArm").hidden = true; return; }
  $("wipeArmText").textContent = tr("Nach {n} falschen Passwörtern in Folge löscht Chiffre den Tresor unwiderruflich, auch den Fingerabdruck. Das trifft auch dich, wenn du dich vertippst. Danach hilft nur eine Sicherung. Möchtest du das?", { n });
  $("wipeArm").hidden = false;
}
function onWipeArmOk() {
  lsSet("chiffre.wipeAfter", Number($("wipeSel").value)); lsDel("chiffre.fails");
  $("wipeArm").hidden = true; refreshWipeNote(); toast("Löschen nach Fehlversuchen ist an");
}
function onWipeArmNo() { $("wipeArm").hidden = true; refreshWipeNote(); }

/* Sicherung */
function pad2(x) { return String(x).padStart(2, "0"); }
function downloadText(name, text) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  const a = h("a", { href: url, download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
async function onExportFile() {
  if (noLock() && !nlBackupPw()) {
    bkPwAsk = "file"; refreshNoLockUI();
    try { $("bkPw1").focus(); } catch (e) {}
    toast("Lege zuerst ein Sicherungspasswort fest."); return;
  }
  bkSavedNote = null;
  let r;
  try { r = await exportBackup(true); } catch (e) { toast(e && e.code === "img" ? e.message : "Das hat nicht geklappt.", 5000); return; }
  if (!r) return;
  const body = JSON.stringify(r.v);
  if (body.length > BACKUP_MAX_CHARS) { toast("Die Sicherung ist zu groß. Entferne einige Bilder."); return; }
  // Unvollständig (beschädigte Bilder fehlen): steht im Dateinamen und in der Meldung nach dem Speichern
  const part = r.damaged.length > 0, note = part ? damagedText(r.damaged, "file") : "";
  const d = new Date();
  const name = "chiffre-sicherung-" + d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()) + (part ? "-unvollstaendig" : "") + ".json";
  if (window.ChiffreNative && typeof window.ChiffreNative.saveFile === "function") {
    bkSavedNote = part ? { note, ids: r.damaged } : null;   // erst vermerken und zeigen, wenn Android gespeichert hat (chiffreSaved)
    window.ChiffreNative.saveFile(name, body);
    return;
  }
  downloadText(name, body);
  if (part) { markPartial(r.damaged); toast(note, 9000); } else { markBackup(); toast("Sicherung erstellt"); }
}
let bkSavedNote = null;
function onFileSaved() {   // Android hat die Sicherungsdatei gespeichert
  const p = bkSavedNote; bkSavedNote = null;
  if (p) { markPartial(p.ids); toast(p.note, 9000); } else markBackup();
}
async function readBackup(fileEl) {   // nur noch als Datei (seit 1.47.0 kein eingefügter Text mehr)
  const f = fileEl.files && fileEl.files[0];
  if (!f) throw new Error(tr("Bitte eine Sicherungsdatei wählen."));
  if (f.size > MAX_BACKUP) throw new Error(tr("Die Datei ist zu groß."));
  const text = (await f.text()).trim();
  if (!text) throw new Error(tr("Das ist keine gültige Sicherung."));
  let v;
  try { v = JSON.parse(text); } catch (e) { throw new Error(tr("Das ist keine gültige Sicherung.")); }
  if (!validVault(v)) throw new Error(tr("Das ist keine gültige Sicherung."));
  return v;
}
async function openBackup(v, pw) {
  const r = await unsealPw(pw, v);
  if (!r) throw new Error(tr("Falsches Passwort oder beschädigte Sicherung."));
  if (Array.isArray(r.data) && r.data.length > NOTES_MAX) throw new Error(tr("Diese Sicherung enthält mehr als {n} Notizen und wird nicht übernommen.", { n: NOTES_MAX.toLocaleString(locale()) }));
  return { k: r.k, notes: cleanNotes(r.data), pw: r.pw };
}
async function onImport(e) {
  e.preventDefault();
  const btn = $("iSubmit"), msg = $("iMsg");
  msg.textContent = ""; btn.disabled = true;
  const gen = lockGen;   // wird zwischendurch gesperrt, darf nichts Entschlüsseltes zurück in den Speicher
  try {
    const v = await readBackup($("iFile"));
    if (gen !== lockGen || !key) return;
    const { k: impKey, notes: incoming } = await openBackup(v, $("iPw").value);
    if (gen !== lockGen || !key) return;
    imgBusy++;
    let missing = 0, fresh;
    try {
      const have = new Set(notes.map(n => n.id));
      fresh = incoming.filter(n => !have.has(n.id));
      if (notes.length + fresh.length > NOTES_MAX) throw new Error(tr("Zusammen mit deinen Notizen wären es mehr als {n}. Es wurde nichts hinzugefügt.", { n: NOTES_MAX.toLocaleString(locale()) }));
      const bi = imgAvailable() ? await openBackupImages(v.imgs, impKey, fresh, gen) : { want: 0, ok: [] };
      if (gen !== lockGen || !key) return;
      const stored = await storeBackupImages(bi.ok, gen);
      if (gen !== lockGen || !key) return;   // schon abgelegte Bilder ohne Notiz räumt die Aufräumung weg
      missing = bi.want - stored;
      const have2 = new Set(notes.map(n => n.id));   // inzwischen dazugekommene Notizen nicht doppelt
      fresh = fresh.filter(n => !have2.has(n.id));
      notes = notes.concat(fresh);
      try { await persist(); } catch (err) { const f = new Set(fresh); notes = notes.filter(n => !f.has(n)); throw err; }   // nicht abgelegt: nichts hinzugefügt (seit 1.45.93)
    } finally { imgBusy--; }
    render();
    $("iFile").value = ""; $("iPw").value = "";
    toast(fresh.length === 1 ? tr("1 Notiz hinzugefügt") : tr("{n} Notizen hinzugefügt", { n: fresh.length }));
    imgLossToast(missing);
  } catch (err) { msg.textContent = err.message || tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; }
}
async function onRestore(e) {
  e.preventDefault();
  const btn = $("rSubmit"), msg = $("rMsg");
  msg.textContent = ""; btn.disabled = true;
  try {
    const gen = lockGen;   // vor dem ersten Wartepunkt merken: eine Sperre irgendwo danach bricht ab
    const v = await readBackup($("rFile"));
    if (gen !== lockGen) return;   // beim Einlesen gesperrt: nichts verändert
    const { k, notes: incoming, pw: rpw } = await openBackup(v, $("rPw").value);
    if (gen !== lockGen) return;   // beim Entschlüsseln gesperrt: nichts verändert
    const { imgs: bImgs, ...vOnly } = v;
    // 1. Erst alles entschlüsseln und prüfen, solange noch nichts verändert ist.
    const bi = imgAvailable() ? await openBackupImages(bImgs, k, incoming, gen) : { want: 0, ok: [] };
    if (gen !== lockGen) return;   // inzwischen gesperrt: nichts verändert
    // 2. Bilder der Sicherung unter neuen Kennungen neben den alten Bestand legen. Klappt das nicht ganz
    //    (z. B. zu wenig Speicher), wird alles Neue wieder entfernt und am bisherigen Tresor nichts verändert.
    const idMap = new Map(), staged = [];
    let fail = "";
    if (imgAvailable() && bi.ok.length) {
      imgBusy++;
      try {
        for (const x of bi.ok) {
          if (gen !== lockGen) { fail = "lock"; break; }
          const nid = uid();
          try { await imgPut({ id: nid, t: await sealImg(k, nid, "t", x.tb), f: await sealImg(k, nid, "f", x.fb) }); staged.push(nid); idMap.set(x.id, nid); }
          catch (e) { fail = "store"; break; }
        }
      } finally { imgBusy--; }
    }
    const dropStaged = async () => { for (const id of staged) { try { await imgDel(id); } catch (e) {} } };
    if (fail) { await dropStaged(); if (fail === "lock") return; throw new Error(tr("Die Bilder dieser Sicherung passen nicht in den Speicher. Am bisherigen Tresor wurde nichts verändert.")); }
    // 3. Neuer Tresor: Notizen zeigen auf die neuen Kennungen (nicht lesbare Bilder fallen weg und werden gemeldet)
    let toSave = vOnly, newNotes = incoming;
    if (imgAvailable() && bi.want) {
      newNotes = cleanNotes(incoming.map(n => (n.img && n.img.length) ? Object.assign({}, n, { img: n.img.map(id => idMap.get(id)).filter(Boolean) }, n.pdf ? { pdf: n.pdf.map(g => g.map(id => idMap.get(id)).filter(Boolean)) } : {}) : n));
      try {
        toSave = await seal(k, newNotes, metaOf(v));
        if (cleanNotes(await unseal(k, toSave)).length !== newNotes.length) throw new Error("check");
      } catch (e) { await dropStaged(); throw new Error(tr("Das hat nicht geklappt.")); }
      if (gen !== lockGen) { await dropStaged(); return; }
    }
    // 4. Umschalten: ein einziger Schreibvorgang. Scheitert er, bleibt der alte Tresor samt Bildern.
    if (gen !== lockGen) { await dropStaged(); return; }   // letzte Prüfung vor dem Umschalten
    const hadStore = storageOk, oldVault = loadVault(), oldMem = memVault;
    saveVault(toSave);
    // Scheitert das Schreiben, gilt wieder genau der vorige Stand. saveVault merkt sich den Tresor zuerst im Arbeitsspeicher: ohne
    // vorigen Tresor blieb dort bis 1.45.90 der nicht gespeicherte stehen, und der Sperrbildschirm tat so, als gäbe es ihn.
    if (hadStore && !storageOk) { if (oldVault) saveVault(oldVault); memVault = oldMem; storageOk = hadStore; await dropStaged(); throw new Error(tr("Speichern fehlgeschlagen.")); }
    key = k; meta = metaOf(v); notes = newNotes;
    // 5. Erst jetzt die alten Bilder entfernen (übrig gebliebene räumt sonst die Aufräumung weg)
    if (imgAvailable()) { try { const keep = new Set(staged); for (const id of await imgIds()) if (!keep.has(id)) await imgDel(id); } catch (e) {} }
    const missing = bi.want - staged.length;
    try { if (bioNative()) window.ChiffreNative.disableBiometric(); } catch (e) {}
    markPw(); resetBackupBase();
    const mig = await migrateKdf(rpw);
    if (gen !== lockGen) { lock(); return; }   // wiederhergestellt, aber inzwischen gesperrt
    enterApp();
    toast("Wiederhergestellt");
    if (mig) toast(mig);
    imgLossToast(missing);
  } catch (err) { msg.textContent = err.message || tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; }
}

/* Sperre */
/* Passwortfelder mit Auge zum Anzeigen. Beim Sperren wird alles wieder verdeckt. */
function eyeIcon(slash) {
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
  const mk = (tag, a) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); s.append(e); };
  mk("path", { d: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" });
  mk("circle", { cx: "12", cy: "12", r: "3" });
  if (slash) mk("path", { d: "M3 3l18 18" });
  return s;
}
function setEye(btn, on) {
  const inp = btn.parentNode.querySelector("input");
  inp.type = on ? "text" : "password";
  btn.setAttribute("aria-pressed", String(on));
  btn.setAttribute("aria-label", tr(on ? "Passwort verbergen" : "Passwort anzeigen"));
  btn.replaceChildren(eyeIcon(on));
}
function addEyes() {
  document.querySelectorAll('input[type="password"]').forEach(inp => {
    const box = h("div", { class: "pwbox" });
    inp.replaceWith(box); box.append(inp);
    const btn = h("button", { class: "eye", type: "button", onclick: () => setEye(btn, btn.getAttribute("aria-pressed") !== "true") });
    box.append(btn); setEye(btn, false);
  });
}
function hideEyes() { document.querySelectorAll(".pwbox .eye").forEach(b => setEye(b, false)); }
let wipingNow = false;
function lock() {
  setSaveBusy(false); setEditBusy(null);   // eine Speichern-Anzeige bleibt nicht hinter dem Sperrbildschirm stehen
  saveDraftNow();   // angefangenen Text (auch im Editor einer Notiz) verschlüsselt sichern, solange der Schlüssel noch da ist
  editDrafts = {}; editFresh.clear(); editLoaded = false; editOpen = null;   // nach dem Entsperren neu laden
  lockGen++;
  stopBackWarm("sperren");
  clearCaptures();
  if (!wipingNow) try { bkDirAuto(); } catch (e) {}
  $("storeHint").hidden = true;   // zuerst: die Sicherung merkt sich die Bild-Kennungen, bevor die Notizen geleert werden
  closeActions();
  hideEyes(); $("filterBar").classList.remove("away");
  key = null; notes = []; openId = null; readId = null; armedId = null; selected.clear(); refreshSelection(); readTrail = []; newLinks = []; try { refreshNewLinks(); } catch (e) {}
  focusAll = false;
  clearInterval(tickTimer);
  $("composer").value = ""; $("titleNew").value = ""; $("autoNew").checked = false; $("pinNew").checked = false; resetRemindUI(); $("addBtn").disabled = true; refreshMore();
  closeViewer(); clearImgCache(); revokeUrls(newImgs); newImgs = []; imgPick = null; clearTimeout(gcT);
  if (dr.open) { dr.open = false; dr.cur = null; dr.strokes = []; dr.hist = []; dr.onDone = null; $("drawSheet").hidden = true; }
  newDraw = null; refreshNewDraw();
  $("iFile").value = ""; $("iPw").value = ""; $("iMsg").textContent = "";
  $("backup").open = false;
  searchQ = ""; tagQ = ""; $("searchBox").value = ""; $("searchClear").hidden = true; $("tagRow").hidden = true;
  undoFn = null; $("toast").hidden = true;
  $("activeList").replaceChildren(); $("expiredList").replaceChildren(); $("soonList").replaceChildren(); $("remindList").replaceChildren(); $("soonSec").hidden = true; $("remindSec").hidden = true;
  forgetCards();   // keine Karte überlebt das Sperren
  glideGlassOff();   // gesperrt mitten im Seitenwechsel: die Leisten sind danach wieder Glas
  showLock();
}
function showLock() {
  const exists = !!loadVault();
  $("lockDiag").textContent = ""; $("lockDiag").hidden = true;
  $("lockTitle").textContent = exists ? tr("Tresor entsperren") : tr("Tresor einrichten");
  $("lockLead").textContent = exists
    ? tr("Gib dein Passwort ein. Die Notizen werden erst dann auf diesem Gerät entschlüsselt.")
    : tr("Lege ein Passwort fest. Alle Notizen werden damit mit AES-256 verschlüsselt, bevor sie gespeichert werden.");
  $("pw2Wrap").hidden = exists; $("pw2").required = !exists;
  $("pwMeterWrap").hidden = exists; if (!exists) $("pw").dispatchEvent(new Event("input"));
  $("setupWarn").hidden = exists;
  $("lockSubmit").textContent = exists ? tr("Entsperren") : tr("Tresor anlegen");
  $("pw").setAttribute("autocomplete", exists ? "current-password" : "new-password");
  $("restoreToggle").hidden = exists;
  $("resetBtn").hidden = !exists;
  $("restoreBox").hidden = true;
  $("wipeBox").hidden = true; $("wipeWord").value = ""; $("wipeGo").disabled = true;
  $("pw").value = ""; $("pw2").value = ""; $("lockMsg").textContent = "";
  genReset(exists);
  $("rFile").value = ""; $("rPw").value = ""; $("rMsg").textContent = "";
  codePending = null; $("codeBox").hidden = true; restoreLockLead(); $("lockForm").hidden = false; $("codeIn").value = "";
  $("nlSetup").hidden = exists || !nlNative();
  const nlo = exists && noLock();
  if (nlo) {   // ohne Passwort: gleich öffnen, ohne Felder und Knöpfe, die in dem Moment nicht zu bedienen sind
    $("lockTitle").textContent = tr("Tresor wird geöffnet");
    $("lockLead").textContent = tr("Einen Moment …");
    $("lockForm").hidden = true; $("resetBtn").hidden = true;
  }
  show("lock");
  refreshBio();
  refreshNoLockUI();
  if (nlo) { $("bioBtn").hidden = true; setTimeout(nlOpen, 0); }
}
/* Zeile unter „Über Chiffre“: wie der Schlüssel aus dem Passwort entsteht */
function refreshKdfLine() {
  const el = $("aboutKdf"); if (!el) return;
  const v = loadVault();
  el.textContent = (!v ? "–" : v.v === 2 ? "Argon2id · " + Math.round(v.m / 1024) + " MiB · t=" + v.t : "PBKDF2-SHA-256 · " + v.iter + "×");
}
/* Alle 30 Sekunden prüft die App, ob sich an der Anzeige durch die Uhrzeit etwas ändert (Restzeit-Texte, Balken, fällig, bald, abgelaufen, Lese-und-weg).
   Nur dann wird die Liste neu aufgebaut. Das spart auf dem Handy jedes Mal 75 bis 200 ms, in denen die Oberfläche steht. */
let renderSig = "";
function timeSig(now) {
  let s = new Date(now).toDateString();
  for (const n of notes) {
    const st = status(n, now);
    s += "|" + st.text + st.cls + Math.round(st.frac * 100) + (isDue(n, now) ? "d" : "") + (isSoon(n, now) ? "s" : "") + (n.expires <= now ? "x" : "") + (burnMode(n) && n.burnOpened && n.burnOpened + BURN_MS <= now ? "b" : "") + "r" + Math.ceil(ringFrac(n, now) * RING_N - 1e-9);
  }
  return s;
}
function tickRender() {
  if (key && openId === null && readId === null && timeSig(Date.now()) !== renderSig) render();
}
/* Passphrase-Vorschlag an drei Stellen (1.45.97): Tresor einrichten (Präfix "gen"), Passwort ändern ("genCh") und Passwort
   festlegen nach „ohne Passwort“ ("genNl"). Überall gleich: Vorschlag nur als Text, „Übernehmen“ füllt nur das verdeckte
   Feld, die Wiederholung tippt man selbst; wer selbst tippt, sieht den Vorschlag nicht mehr. */
const GENS = {};
function genEl(p, id) { return $(p + id); }
function genShow(p, taken) {
  const g = GENS[p]; if (!g) return;
  genEl(p, "Btn").hidden = true; genEl(p, "Card").hidden = false;
  genEl(p, "Words").textContent = g.cur;
  genEl(p, "Ok").hidden = !taken; genEl(p, "Take").hidden = !!taken; genEl(p, "Note").hidden = !!taken;
}
function genClear(p) {
  const g = GENS[p]; if (!g || !genEl(p, "Wrap")) return;
  g.cur = "";
  genEl(p, "Btn").hidden = false; genEl(p, "Card").hidden = true; genEl(p, "Words").textContent = "";
}
function genReset(hide) {   // Sperrbildschirm, Entsperren, Sperren: kein Vorschlag mehr im DOM, an keiner der drei Stellen
  for (const p of Object.keys(GENS)) genClear(p);
  if ($("genWrap")) $("genWrap").hidden = !!hide;
}
function bindGenAt(p, pwId, pw2Id) {
  if (!genEl(p, "Wrap") || GENS[p]) return;
  const g = GENS[p] = { cur: "", filling: false }, pw = $(pwId), pw2 = $(pw2Id);
  genEl(p, "Btn").addEventListener("click", () => { g.cur = genPhrase(5); genShow(p, false); });
  genEl(p, "Again").addEventListener("click", () => {
    const wasTaken = !genEl(p, "Ok").hidden;
    g.cur = genPhrase(5); genShow(p, false);
    if (wasTaken) { pw.value = ""; pw2.value = ""; pw.dispatchEvent(new Event("input")); }   // der alte Vorschlag gilt nicht mehr
  });
  genEl(p, "Take").addEventListener("click", () => {
    if (!g.cur) return;
    g.filling = true;
    pw.value = g.cur; pw.dispatchEvent(new Event("input"));   // nur das verdeckte Feld, das Wiederholungsfeld bleibt leer
    g.filling = false;
    pw2.value = ""; genShow(p, true);
    try { pw2.focus(); } catch (e) {}
  });
  const det = genEl(p, "Wrap").closest("details");
  if (det) det.addEventListener("toggle", () => { if (!det.open) genClear(p); });   // Bereich zugeklappt: Vorschlag weg
  pw.addEventListener("input", () => {   // eigenes Passwort getippt: der Vorschlag verschwindet, damit klar ist, was gilt
    if (g.filling || genEl(p, "Card").hidden) return;
    if (pw.value && (pw.value !== g.cur || genEl(p, "Ok").hidden)) genClear(p);
  });
}
function bindGen() {
  bindGenAt("gen", "pw", "pw2");
  bindGenAt("genCh", "pwNew", "pwNew2");
  bindGenAt("genNl", "nlNew", "nlNew2");
}

/* Einstellungen als Zeilen (1.45.98, Stufe 2): Knopfreihen werden zu Zeilen „Titel … Wert ›“ in Gruppen; ein Tipp öffnet die Auswahl
   von unten. Die bisherigen Knöpfe bleiben (verborgen) die eigentliche Bedienung: die Auswahl tippt sie an, die Zeile liest ihren Stand. */
function rowifyPanel(panel, groups) {
  if (!panel || panel._rowified) return;
  panel._rowified = true;
  const firstBody = [...panel.children].find(c => c.tagName !== "SUMMARY");
  for (const [title, rows] of groups) {
    const grp = h("div", { class: "set-rows" });
    const head = h("div", { class: "set-sec-head" }, h("span", null, title));
    panel.insertBefore(head, firstBody); panel.insertBefore(grp, firstBody);
    for (const [id, hint] of rows) {
      const g = $(id); if (!g) continue;
      const wrap = g.parentElement, lab = g.previousElementSibling, notes = [...wrap.querySelectorAll(":scope > .sublabel")].filter(p => p !== lab);
      const label = () => (lab ? lab.textContent : g.getAttribute("aria-label") || "").trim();
      const tx = h("strong", null, ""), val = h("span", { class: "set-val" });
      const row = h("button", { class: "set-pick" + (wrap.classList.contains("adv-only") ? " adv-only" : ""), type: "button", id: id + "Row" },
        h("span", { class: "set-row-tx" }, tx, h("small", null, hint)), h("span", { class: "set-pill" }, val, svgIcon("caret")));
      const upd = () => {
        tx.textContent = label();
        const on = g.querySelector('.chip[aria-pressed="true"]:not([hidden])');
        val.textContent = on ? on.textContent.trim() : "";
        row.hidden = wrap.hidden;
      };
      new MutationObserver(upd).observe(wrap, { subtree: true, attributes: true, childList: true, characterData: true });
      row.addEventListener("click", () => {
        const chips = [...g.querySelectorAll(".chip")].filter(c => !c.hidden);
        openActions(label(), chips.map(c => ({ icon: c.getAttribute("aria-pressed") === "true" ? "check" : "blank", label: c.textContent.trim(), run: () => { c.click(); } })));
        const items = document.querySelectorAll(".act:not(.closing) .act-list .act-item");
        items.forEach((b, i) => { const on = !!chips[i] && chips[i].getAttribute("aria-pressed") === "true"; b.classList.add("pick"); b.classList.toggle("on", on); b.setAttribute("role", "menuitemradio"); b.setAttribute("aria-checked", String(on)); });
        const list = document.querySelector(".act:not(.closing) .act-list");
        if (list) { list.prepend(h("p", { class: "sublabel act-title" }, label())); notes.filter(n => !n.hidden).forEach(n => list.append(h("p", { class: "sublabel act-note" }, n.textContent))); }
      });
      wrap.classList.add("rowed");
      grp.append(row);
      upd();
    }
    if (grp.children.length && [...grp.children].every(r => r.classList.contains("adv-only"))) { head.classList.add("adv-only"); grp.classList.add("adv-only"); }
  }
}


/* Sicherheit als Karten (1.45.98, Stufe 2). Wie beim Aussehen bleiben die bisherigen Bedienelemente (Auswahllisten, Knöpfe, Formulare)
   die eigentliche Bedienung: Zeilen, Pillen und Schalter lesen ihren Stand und betätigen sie nur. */
/* „?“ auf den Unterseiten: kurze Erklärung der Seite von unten. Nur wo es etwas zu erklären gibt. */
const SUB_HELP = {
  themePanel: ["Aussehen", "Diese Einstellungen ändern nur die Darstellung auf diesem Gerät. Sie gelten sofort und verändern keine Notizen."],
  listPanel: ["Notizenliste", "Hier legst du fest, wie die Notizenliste aussieht und was beim Antippen einer Notiz passiert. Das ändert nur die Darstellung, keine Notizen."],
  backup: ["Sicherung", "Die Sicherung ist so verschlüsselt wie dein Tresor und nur mit deinem Passwort lesbar. Sie enthält die Notizen zum Zeitpunkt des Sicherns, auch wenn sie später ablaufen. Am meisten bringt eine Sicherung außerhalb des Handys, etwa auf einer SD-Karte, einem USB-Stick oder einem Computer."],
  remindPanel: ["Benachrichtigungen", "Die Benachrichtigungen sind neutral: „Eine Notiz ist abgelaufen“ und, bei Notizen mit automatischem Löschen, „Eine Notiz wird bald gelöscht“. Der Text der Notiz steht nie darin."],
  secPanel: ["Sicherheit", "Deine Notizen sind immer verschlüsselt. Hier legst du fest, wann sich Chiffre sperrt und wie du es wieder öffnest. Fingerabdruck und Code sind Abkürzungen: Das Passwort öffnet Chiffre immer. Unter „Notfall“ stehen Funktionen, die den Tresor unwiderruflich löschen können."]
};
function refreshSubHelp() { const d = menuSub(), b = $("subHelp"); if (b) b.hidden = !d || !SUB_HELP[d.id]; }
function openSubHelp() {
  const d = menuSub(); let t = d && SUB_HELP[d.id]; if (!t) return;
  if (d.id === "remindPanel") {   // die Erklärungen zu Wecker und Morgen-Überblick stehen nicht mehr unter den Schaltern, sondern hier
    const extra = ["alarmWrap", "morningWrap"].map(id => $(id)).filter(w => w && !w.hidden).flatMap(w => [...w.querySelectorAll(":scope > p")]).filter(p => advMode() || !p.classList.contains("adv-only")).map(p => p.textContent.trim());
    t = [t[0], [tr(t[1])].concat(extra).join("\n\n")];
  }
  if (d.id === "backup" && advMode() && $("bkLead")) t = [t[0], $("bkLead").textContent.trim() + " " + tr("Am meisten bringt eine Sicherung außerhalb des Handys, etwa auf einer SD-Karte, einem USB-Stick oder einem Computer.")];
  openActions(tr(t[0]), []);
  const list = document.querySelector(".act:not(.closing) .act-list");
  if (list) list.append(h("p", { class: "sublabel act-title" }, tr(t[0])), h("p", { class: "act-help" }, tr(t[1])));
}
function setRow(id, title, hint, right) {
  const tx = h("strong", null, title), sm = h("small", null, hint || "");
  const row = h("div", { class: "set-pick set-line", id }, h("span", { class: "set-row-tx" }, tx, sm), right || "");
  row._tx = tx; row._sm = sm;
  return row;
}
function pickRowFor(selId, rowId, title, hint, noteFn) {
  const sel = $(selId), val = h("span", { class: "set-val" });
  const row = h("button", { class: "set-pick", type: "button", id: rowId }, h("span", { class: "set-row-tx" }, h("strong", null, title), h("small", null, hint)), h("span", { class: "set-pill" }, val, svgIcon("caret")));
  row._sm = row.querySelector("small");
  row._sync = () => { const o = sel.options[sel.selectedIndex]; val.textContent = o ? o.textContent.trim().replace(/ Minuten?\b/, " Min.").replace(/ minutes?\b/, " min") : ""; };   // in der Pille kurz, in der Auswahl ausgeschrieben
  row.addEventListener("click", () => {
    const opts = [...sel.options];
    openActions(tr(title), opts.map(o => ({ icon: o.value === sel.value ? "check" : "blank", label: o.textContent.trim(), run: () => { if (sel.value !== o.value) { sel.value = o.value; sel.dispatchEvent(new Event("change", { bubbles: true })); } row._sync(); syncSecRows(); } })));
    const items = document.querySelectorAll(".act:not(.closing) .act-list .act-item");
    items.forEach((b, i) => { const on = !!opts[i] && opts[i].value === sel.value; b.classList.add("pick"); b.classList.toggle("on", on); b.setAttribute("role", "menuitemradio"); b.setAttribute("aria-checked", String(on)); });
    const list = document.querySelector(".act:not(.closing) .act-list");
    const note = noteFn ? noteFn() : "";
    if (list) { list.prepend(h("p", { class: "sublabel act-title" }, tr(title))); if (note) list.append(h("p", { class: "sublabel act-note" }, note)); }
  });
  row._sync();
  return row;
}
function swFor(id, label) {
  const b = h("button", { class: "set-sw", type: "button", role: "switch", id, "aria-checked": "false", "aria-label": label }, h("span", { class: "set-sw-k" }));
  return b;
}
let secRowsBuilt = false;
function buildSecRows() {
  if (secRowsBuilt || !$("secPanel")) return; secRowsBuilt = true;
  const sp = $("secPanel"); sp.classList.add("set-page");
  // Statuszeile oben
  const stat = h("p", { class: "set-status", id: "secStatus" }, svgIcon("okc", "i ok"), svgIcon("info", "i nl"), h("span", { id: "secStatusText" }, ""));
  sp.insertBefore(stat, $("advActive"));
  // Entsperren: Sperre, Fingerabdruck, Code in einer Karte
  const ub = $("grpUnlock").querySelector(".more-body");
  const c1 = h("div", { class: "set-rows set-card-sec", id: "secUnlockCard" });
  const lockRow = pickRowFor("lockSel", "lockRow", "Automatisch sperren", "Tresor sperren bei Inaktivität", () => $("lockNote").textContent);
  $("lockSel").closest("section").classList.add("rowed");
  const bioSw = swFor("bioSw", "Fingerabdruck"), bioRow = setRow("bioRow", "Fingerabdruck nutzen", "", bioSw);
  const codeSw = swFor("codeSw", "Code nach Fingerabdruck"), codeRow = setRow("codeRow", "Code nach Fingerabdruck", "", codeSw);
  c1.append(lockRow, bioRow, $("bioPanel"), codeRow, $("codePanel"));
  ub.prepend(c1);
  $("bioPanel").classList.add("set-fold-body"); $("codePanel").classList.add("set-fold-body");
  bioSw.addEventListener("click", () => {
    if (bioSw.disabled) return;
    if (bioSw.getAttribute("aria-checked") === "true") { $("bioOff").click(); return; }
    bioFolded = !bioFolded; $("bioMsg").textContent = ""; refreshBio();
    if (!bioFolded) { try { $("bioPw").focus(); } catch (e) {} }
  });
  codeSw.addEventListener("click", () => {
    if (codeSw.getAttribute("aria-checked") === "true") { $("codePanel").classList.add("code-open"); $("codeOff").click(); return; }
    $("codePanel").classList.toggle("code-open"); syncSecRows();
    if ($("codePanel").classList.contains("code-open")) { try { $("codePw").focus(); } catch (e) {} }
  });
  codeRow.querySelector(".set-row-tx").addEventListener("click", () => { if (codeSw.getAttribute("aria-checked") === "true" && advMode()) { $("codePanel").classList.toggle("code-open"); syncSecRows(); } });
  // Passwort: Abfrage, Ändern, Ohne Passwort öffnen in einer Karte
  const pb = $("grpPw").querySelector(".more-body");
  const c2 = h("div", { class: "set-rows set-card-sec", id: "secPwCard" });
  const pwRow = pickRowFor("pwSel", "pwRow", "Passwort abfragen", "Auch wenn der Fingerabdruck an ist", () => tr("Damit du dein Passwort nicht vergisst, fragt Chiffre es ab und zu statt des Fingerabdrucks ab."));
  pwRow.classList.add("adv-only");
  $("pwWrap").classList.add("rowed");
  c2.append(pwRow, $("pwPanel"), $("nlOnPanel"));
  pb.prepend(c2);
  const fold = (d, hint) => { d.classList.add("set-fold"); const sm = d.querySelector(":scope > summary"); const t = sm.querySelector("span"); const tx = h("span", { class: "set-row-tx" }, h("strong", null, t.textContent), h("small", null, hint)); t.replaceWith(tx); sm.append(svgIcon("chevr", "set-chev")); };   // Pfeil rechts wie bei den übrigen Zeilen (seit 1.47.0)
  fold($("pwMore"), "Neues Passwort festlegen");
  fold($("nlOnMore"), "Chiffre öffnet sich dann ohne Abfrage");
  // Notfall
  const am = $("advMore"); am.classList.add("set-fold");
  { const sm = am.querySelector(":scope > summary"); const tx = h("span", { class: "set-row-tx" }); tx.append(h("strong", null, $("advTitle")), $("advSum")); sm.querySelector("svg").remove(); sm.append(tx, svgIcon("chevr", "set-chev")); }
  const adv = $("advPanel"); adv.classList.add("set-rows", "set-card-sec");
  adv.before(h("div", { class: "set-sec-head", id: "advHead" }, h("span", null, "Notfall & Erweitert")));
  const wipeRow = pickRowFor("wipeSel", "wipeRow", "Nach Fehlversuchen löschen", "Löscht den Tresor nach falschen Passwörtern", () => tr("Das trifft auch dich, wenn du dich vertippst. Danach hilft nur eine Sicherung."));
  $("wipeSel").closest("label").classList.add("rowed");
  $("wipeSel").closest("label").before(h("div", { class: "set-rows set-inner" }, wipeRow));
  // Ohne Passwort (eigener Zustand)
  $("grpNoLock").querySelector(".more-body").classList.add("set-card-sec");
  // Gruppen sind auf der Seite feste Abschnitte, keine Klappen mehr
  document.querySelectorAll("#secPanel details.grp > summary").forEach(s => s.addEventListener("click", e => e.preventDefault()));
  syncSecRows();
}
function syncSecRows() {
  if (!secRowsBuilt) return;
  const n = bioNative(); let st = 0, on = false;
  try { if (n) { st = n.biometricStatus(); on = !!n.biometricEnabled(); } } catch (e) {}
  ["lockRow", "pwRow", "wipeRow", "bkSelRow", "warnRow"].forEach(id => { const r = $(id); if (r && r._sync) r._sync(); });
  const bioRow = $("bioRow"), bioSw = $("bioSw"), bp = $("bioPanel");
  bioRow.hidden = bp.hidden;
  bioSw.setAttribute("aria-checked", String(on)); bioSw.disabled = st !== 2;
  const lv = keyLvCache.bio;
  bioRow._sm.textContent = st === 1 ? tr("Zuerst in den Android-Einstellungen einrichten")
    : on ? (lv === "strongbox" ? tr("Schlüssel im Sicherheitschip (StrongBox)") : lv === "tee" || lv === "secure" ? tr("Schlüssel in Hardware geschützt") : tr("Eingeschaltet"))
    : tr("Mit dem Fingerabdruck entsperren");
  // Ausklappbereich nur, wenn es etwas zu tun oder zu lesen gibt
  bp.classList.toggle("fold-open", !$("bioForm").hidden || !!$("bioMsg").textContent || st === 1);
  const cp = $("codePanel"), codeRow = $("codeRow"), codeSw = $("codeSw"), active = st === 2 && on && bioCodeOn();
  codeRow.hidden = cp.hidden;
  codeSw.setAttribute("aria-checked", String(active));
  codeRow._sm.textContent = active ? tr(advMode() ? "An · Tippe hier, um ihn zu ändern" : "An") : tr("Zusätzlicher Zahlencode");
  cp.classList.toggle("fold-open", cp.classList.contains("code-open") || !!$("codeSetMsg").textContent);
  if (!active && !cp.classList.contains("code-open")) $("codeSetMsg").textContent && 0;
  const pr = $("pwRow"); if (pr) { pr.hidden = $("pwWrap").hidden; const pd = pwEveryDays(); let lp = 0; try { lp = Number(localStorage.getItem("chiffre.lastPw")); } catch (e) {} if (!(lp > 0)) lp = Date.now();   // nur lesen: nach dem Löschen darf hier kein Merker neu entstehen
    pr._sm.textContent = pd === 0 ? tr("Trotz Fingerabdruck: nie") : tr("Trotz Fingerabdruck · bis {d}", { d: new Date(lp + pd * DAY).toLocaleDateString(locale(), { day: "2-digit", month: "2-digit", year: "numeric" }) }); }
  const t = $("secStatusText"); if (t) t.textContent = noLock() ? tr("Ohne Passwort") : (($("grpUnlockSum") && $("grpUnlockSum").textContent) || "");
  const as = $("advSum"); if (as && !as.textContent) as.textContent = tr(advMode() ? "Zerstörungscode, Löschen nach Fehlversuchen" : "Löschen nach Fehlversuchen");
  const ah = $("advHead"); if (ah) ah.hidden = $("advPanel").hidden || noLock();
}

/* Notizenliste, Sicherung, Benachrichtigungen als Karten (1.45.99). Gleiches Prinzip wie bei Aussehen und Sicherheit:
   die bisherigen Bedienelemente bleiben die Bedienung; Kontrollkästchen werden zu Schaltern, Knöpfe zu Zeilen. */
function setFold(d, hint) {
  if (!d || d._folded) return; d._folded = 1;
  d.classList.add("set-fold");
  const sm = d.querySelector(":scope > summary"); if (!sm) return;
  sm.querySelectorAll(":scope > svg").forEach(x => x.remove());
  const t = sm.querySelector(":scope > span:not(.sublabel)"), sub = sm.querySelector(":scope > .sublabel");
  const tx = h("span", { class: "set-row-tx" }, h("strong", null, t ? t.textContent : ""));
  if (sub) tx.append(sub);
  tx.append(h("small", { class: "set-hint" }, hint || ""));
  if (t) t.remove();
  sm.append(tx, svgIcon("chevr", "set-chev"));
}
function switchRow(cbId, hint, short) {
  const cb = $(cbId); if (!cb) return null;
  const lab = cb.closest("label"); if (!lab || lab._sw) return lab; lab._sw = 1;
  const nodes = [...lab.childNodes].filter(n => n !== cb);
  const st = h("strong");
  if (short) { st.textContent = short; nodes.forEach(n => n.remove()); }
  else { nodes.forEach(n => st.append(n)); if (st.firstChild && st.firstChild.nodeType === 3) st.firstChild.textContent = st.firstChild.textContent.replace(/^\s+/, ""); }   // Elemente wie #bkRemindLbl bleiben erhalten
  lab.append(h("span", { class: "set-row-tx" }, st, h("small", { class: "set-hint" }, hint || "")), cb);
  lab.classList.add("set-pick", "set-check");
  cb.classList.add("set-sw-in"); cb.setAttribute("role", "switch");
  return lab;
}
function actRow(btnId, hint) {
  const b = $(btnId); if (!b || b._act) return b; b._act = 1;
  const t = b.textContent.trim();
  b.replaceChildren(h("span", { class: "set-row-tx" }, h("strong", null, t), h("small", { class: "set-hint" }, hint || "")), svgIcon("chevr", "set-chev"));
  b.className = b.className.replace(/\bbtn\b|\bsmall\b|\bquiet\b/g, "").trim() + " set-pick set-act";
  return b;
}
function card(...kids) { return h("div", { class: "set-rows set-card-sec" }, ...kids.filter(Boolean)); }
function secHead(t, cls) { return h("div", { class: "set-sec-head" + (cls ? " " + cls : "") }, h("span", null, t)); }
function mirrorStatus(srcId, id, icon) {
  const src = $(srcId); if (!src) return null;
  const st = h("p", { class: "set-status", id }, svgIcon(icon, icon === "info" ? "i" : "i ok"), h("span", null, ""));
  const upd = () => { const t = src.textContent.trim(); st.lastChild.textContent = t; st.hidden = !t || src.hidden; };
  new MutationObserver(upd).observe(src, { childList: true, characterData: true, subtree: true, attributes: true });
  upd(); return st;
}
let moreRowsBuilt = false;
function buildMoreRows() {
  if (moreRowsBuilt) return; moreRowsBuilt = true;
  // Notizenliste
  const lp = $("listPanel");
  if (lp) {
    rowifyPanel(lp, [
      ["Darstellung", [["viewChips", "Wie die Notizen aufgelistet werden"], ["sortChips", "Reihenfolge in der Liste"], ["startChips", "Welche Seite Chiffre zuerst zeigt"]]],
      ["Bedienung", [["tapChips", "Gleich bearbeiten oder erst lesen"]]]]);
    const row = h("button", { class: "set-pick", type: "button", id: "tagAdminRow", onclick: openTagAdmin },
      h("span", { class: "set-row-tx" }, h("strong", null, "Etiketten verwalten"), h("small", null, "In allen Notizen umbenennen oder entfernen")),
      h("span", { class: "set-pill" }, h("span", { class: "set-val" }), svgIcon("chevr")));
    lp.append(secHead("Etiketten", "adv-only"), h("div", { class: "set-rows adv-only" }, row));
    refreshTagAdmin();
  }
  // Sicherung
  const bp = $("backup");
  if (bp) {
    bp.classList.add("set-page");
    const first = [...bp.children].find(c => c.tagName !== "SUMMARY");
    const stat = mirrorStatus("bkLast", "bkStatus", "info");
    if (stat) bp.insertBefore(stat, first);
    { const e = $("bkShort"); if (e) e.classList.add("set-intro"); const l = $("bkLead"); if (l) l.classList.add("rowed"); }   // die lange Fassung steht unter „?“
    const dl = actRow("expDownload", "Verschlüsselte Datei, nur mit Passwort lesbar");   // „Text kopieren“ gibt es seit 1.47.0 nicht mehr (Datei oder Sicherungsordner)
    const rowBox = dl && dl.parentElement;
    const rem = switchRow("bkRemind", "");
    if (rem) rem.querySelector(".set-hint").textContent = tr("Chiffre erinnert dich, wenn es Zeit ist");
    const bkRow = pickRowFor("bkSel", "bkSelRow", "Ans Sichern erinnern", "Chiffre erinnert dich, wenn es Zeit ist");
    bkRow.classList.add("adv-only"); $("bkSel").closest("label").classList.add("rowed");
    setFold($("bkDirWrap"), "Automatisch in einen Ordner deiner Wahl");
    setFold($("impMore"), "Vorhandene Notizen bleiben erhalten");
    const c1 = card(dl, rem, bkRow, $("bkDirWrap"));
    const c2 = card($("impMore"));
    if (rowBox) rowBox.remove();
    bp.append(secHead("Sichern"), c1, secHead("Wiederherstellen"), c2);
    const pwb = $("bkPwBox"); if (pwb) { pwb.classList.add("set-boxcard"); c1.before(pwb); }
  }
  // Benachrichtigungen
  const rp = $("remindPanel"), rn = $("remindNative");
  if (rp && rn) {
    rp.classList.add("set-page");
    const stat = mirrorStatus("remindNext", "remindStatus", "bell");
    if (stat) { stat.classList.add("adv-only"); rp.insertBefore(stat, $("remindWebNote")); }   // wie #remindNext nur in Erweitert
    $("remindWebNote").classList.add("set-intro");
    const r1 = switchRow("remindToggle", "Bei Erinnerung und Ablauf", "Benachrichtigungen");
    const r2 = switchRow("alarmToggle", "Klingelt auch im Vibrationsmodus", "Wie ein Wecker");
    const aw = $("alarmWrap"); aw.querySelectorAll(":scope > p").forEach(p => p.classList.add("rowed"));
    const snd = actRow("remindSound", "Einstellungen von Android"); if (snd) snd.classList.add("adv-only");
    const mw = $("morningWrap"); const r3 = switchRow("morningToggle", "Kurz, was heute ansteht");
    mw.querySelectorAll(":scope > p").forEach(p => p.classList.add("rowed"));
    const mo = $("morningOpts"); mo.classList.add("set-fold-body", "fold-open");
    const warn = pickRowFor("warnSel", "warnRow", "Vorwarnung vor dem Löschen", "Bei Notizen mit automatischem Löschen");
    warn.classList.add("adv-only"); $("warnSel").closest("label").classList.add("rowed");
    rn.querySelectorAll(":scope > p.lead").forEach(p => p.classList.add("rowed"));
    rn.append(secHead("Erinnerungen"), card(r1, aw, snd), secHead("Morgen-Überblick"), card(mw), secHead("Ablauf", "adv-only"), h("div", { class: "set-rows set-card-sec adv-only" }, warn));
  }
  // Über Chiffre (seit 1.47.0 im Stil der anderen Seiten): Angaben als Zeilen in Karten, Kopieren als Symbol am Zeilenende.
  // Vorher stand alles untereinander mit je einem eigenen Knopf und war sehr lang. Die Felder bleiben dieselben Elemente.
  const abp = $("aboutPanel");
  if (abp) {
    abp.classList.add("set-page");
    const info = (label, valId, copyId, inline) => {
      const v = $(valId); if (!v) return null;
      v.classList.add("sublabel", "about-val"); v.style.margin = "0";
      // kurze Angaben in einer Zeile (Wert rechts), Adressen und Wortlisten zweizeilig
      const row = inline ? h("div", { class: "set-pick about-row about-inline" }, h("strong", null, label), v)
        : h("div", { class: "set-pick about-row" }, h("span", { class: "set-row-tx" }, h("strong", null, label), v));
      const cb = copyId && $(copyId);
      if (cb) { cb.className = "btn icon about-copy"; cb.removeAttribute("style"); cb.setAttribute("aria-label", tr("Kopieren")); cb.title = tr("Kopieren"); cb.replaceChildren(svgIcon("copy")); row.append(cb); }
      return row;
    };
    const wl = [...abp.querySelectorAll(":scope > div > p.sublabel")].find(p => p.textContent.trim() === "Wortlisten für Passphrasen");
    const wlText = wl && wl.nextElementSibling; if (wlText) wlText.id = "aboutWords";
    const rows = [["Version", "aboutVer"], ["Verschlüsselung", "aboutEnc"], ["Schlüssel", "aboutKdf"], ["Entwickelt von", "aboutName"]].map(([l, id]) => info(l, id, null, true));
    const links = [["E-Mail", "aboutMail", "aboutMailCopy"], ["Website", "aboutWeb", "aboutWebCopy"], ["Quellcode", "aboutRepo", "aboutRepoCopy"]].map(([l, id, c]) => info(l, id, c));
    const words = info("Wortlisten für Passphrasen", "aboutWords");
    const lead = abp.querySelector(":scope > p.lead");
    abp.querySelectorAll(":scope > div:not(.about-logo)").forEach(d => { if (!d.querySelector("[id]")) d.remove(); });
    [...abp.querySelectorAll(":scope > div:not(.about-logo)")].forEach(d => { if (!d.children.length) d.remove(); });
    // der Hinweis „Alles bleibt auf diesem Gerät …“ steht klein unter dem Namen, statt eine eigene Zeile am Ende zu belegen
    if (lead) { lead.classList.add("about-lead"); $("aboutLogo").append(lead); }
    abp.append(secHead("App"), card(...rows, words), secHead("Kontakt"), card(...links));
  }
}
function resetFilters() {   // „Keine Treffer.“: Suche und Schlagwort auf einen Tipp zurücksetzen
  searchQ = ""; tagQ = ""; $("searchBox").value = ""; $("searchClear").hidden = true;
  render();
}
function enterApp() {
  lsDel("chiffre.fails");
  if (!$("lockView").hidden) haptic("confirm");
  $("pw").value = ""; $("pw2").value = ""; $("rPw").value = "";
  genReset(true);   // die vorgeschlagene Passphrase steht danach nirgends mehr auf der Seite
  showStoreState();
  show("app"); render(); gcImages();
  loadCustomColors().then(() => applyCustomColors());
  refreshBackupHint(); refreshBackupInfo(); refreshBackupDir(); refreshStoreHint(); refreshLockNote(); refreshWipeNote();
  refreshBio(); refreshKdfLine(); refreshNoLockUI();
  if (focusAll) { focusAll = false; render(); }   // beim Öffnen wieder mit dem Fokus beginnen
  // Chiffre öffnet immer so, wie eingestellt. Wird bald etwas automatisch gelöscht, kommt beim Schreiben ein Hinweis mit "Ansehen".
  const openReq = takeOpen(), fromNote = openReq === "notes" || openReq === "warn";   // aus einer Meldung geöffnet: gleich die Notizen zeigen
  showPage(fromNote ? "notes" : startMode());
  if (!fromNote) writeReady();
  const sharedText = applyShared(), sharedMedia = applySharedMedia();
  restoreDraft();   // ein angefangener Entwurf steht wieder im Editor
  const shared = sharedText || sharedMedia;   // Geteiltes hat Vorrang vor dem Hinweis unten
  // Aus der Vorwarnung vor dem Löschen geöffnet: die betroffene Notiz zeigen (hat Vorrang vor einem Entwurf beim Bearbeiten)
  if (openReq === "warn" && !shared) openFirstWarned();
  restoreEditDrafts(!shared && openReq !== "warn");   // eine Notiz mit ungespeicherten Änderungen geht wieder im Editor auf (nicht, wenn gerade etwas geteilt wurde oder die Vorwarnung geöffnet hat)
  if (!shared && curPage === "write") {
    const gone = warnedNotes(Date.now());
    if (gone.length) {
      // erst wenn die Tastatur steht: sonst springt der Hinweis mit ihr nach oben
      const gen = lockGen;
      setTimeout(() => {
        if (!key || gen !== lockGen || curPage !== "write") return;
        const x = span(gone[0].expires - Date.now()), first = gone[0].id;
        toastAction(gone.length === 1 ? tr("Eine Notiz wird in {x} gelöscht", { x }) : tr("{n} Notizen werden bald gelöscht, die erste in {x}", { n: gone.length, x }), "Ansehen", () => openWarned(first), 10000);
      }, 900);
    }
  }
  clearInterval(tickTimer);
  tickTimer = setInterval(tickRender, 30000);
  scheduleBackWarm(1500);   // fürs erste Zurückwischen, falls es auf dem Sperrbildschirm nicht geklappt hat
}
/* "Ansehen" beim Hinweis auf baldiges Löschen (seit 1.45.91): erst zu den Notizen, dann öffnet sich die Notiz, die als Erste
   gelöscht wird, zum Lesen. Vorher führte der Knopf nur zur Liste, und im Fokus (höchstens 4 Notizen, erledigte nie) stand sie
   oft gar nicht. Eine Lese-und-weg-Notiz fragt wie beim Antippen erst nach. Ist sie inzwischen weg oder ist gerade ein
   Editor offen, bleibt es bei der Liste. */
function warnedNotes(now) {   // Notizen, die bald automatisch gelöscht werden (im Zeitraum der Vorwarnung), die erste zuerst
  return notes.filter(n => autoDel(n) && !isNever(n) && n.expires > now && n.expires - now <= warnMs() && !seriesActive(n)).sort((a, b) => a.expires - b.expires);
}
function openFirstWarned() { const w = warnedNotes(Date.now()); if (w.length) openWarned(w[0].id); }   // auch aus der Android-Meldung (seit 1.45.91)
function openWarned(id) {
  afterKeyboard(() => {
    if (!key) return;
    showPage("notes");
    const ga = glideAnims ? glideAnims.slice() : [];   // gleitet die Liste gerade herein (auch vom Entsperren her), erst danach
    const go = () => {
      const n = notes.find(x => x.id === id);
      if (!key || curPage !== "notes" || !n || openId) return;
      burnGate(n, () => { armedId = null; readTrail = []; readId = n.id; openId = null; render(); });
    };
    if (ga.length) Promise.all(ga.map(a => a.finished)).then(go, go); else go();   // die Notiz gleitet herein, wenn die Liste steht
  });
}
// Aus einer anderen App geteilt (Artikel, Link, Text): nach dem Entsperren steht er im Schreiben-Bildschirm, gespeichert wird erst mit "Speichern"
function applyShared() {
  const n = window.ChiffreNative;
  if (!key || !n || typeof n.takeShared !== "function") return false;
  let t = ""; try { t = String(n.takeShared() || ""); } catch (e) {}
  t = t.trim(); if (!t) return false;
  if (openId || readId) { try { closeNote(); } catch (e) {} }
  if (!$("menuSheet").hidden) { try { closeMenu(); } catch (e) {} }
  if (CF1.looks(t)) {   // ein CF1-Code (etwa aus der Kamera geteilt): gleich zum Öffnen, nicht als Text in die neue Notiz
    showPage("write");
    setTimeout(() => { if (key) openActions(tr("QR-Notiz öffnen"), [], () => cf1OpenPanel(t)); }, 0);
    return true;
  }
  const c = $("composer");
  c.value = c.value.trim() ? c.value.replace(/\s+$/, "") + "\n\n" + t : t;
  c.dispatchEvent(new Event("input", { bubbles: true }));
  showPage("write");
  writeReady();
  toast(tr("Geteilt: steht zum Speichern bereit"));
  return true;
}
/* Aus einer anderen App geteilte Bilder oder eine PDF: Android hat sie schon gelesen und hält sie nur im Arbeitsspeicher.
   Nach dem Entsperren kommen sie wie über „Hinzufügen“ an die neue Notiz (dieselben Grenzen, eine PDF ganz oder gar nicht)
   und werden erst beim Speichern verschlüsselt abgelegt. Danach verwirft Android seine Kopie sofort. */
let shareMediaRun = false;
function dropSharedMedia() { try { const n = window.ChiffreNative; if (n && typeof n.dropSharedMedia === "function") n.dropSharedMedia(); } catch (e) {} }
function applySharedMedia() {
  const n = window.ChiffreNative;
  if (!key || !n || typeof n.sharedMedia !== "function" || shareMediaRun) return false;
  let s = ""; try { s = String(n.sharedMedia() || ""); } catch (e) {}
  if (!s) return false;
  if (s === "busy") return true;   // wird noch gelesen: Android meldet sich, sobald es fertig ist
  let info = null; try { info = JSON.parse(s); } catch (e) {}
  if (!info || (info.kind !== "img" && info.kind !== "pdf")) { dropSharedMedia(); return false; }
  const pdf = info.kind === "pdf";
  if (info.err || !info.count) {
    dropSharedMedia();
    if (info.err === "perm") toast("Die geteilte Datei ist nicht mehr lesbar. Bitte noch einmal teilen.", 4000);
    else if (info.err === "busy") toast("Ein früheres Teilen ist noch nicht fertig. Versuche es gleich noch einmal.", 4000);
    else if (pdf) window.chiffrePdf(info.err || "bad", info.total, info.max, info.mb, info.tmb);
    else if (info.err === "big") toast(info.total > 1 ? "Diese Bilder sind zu groß." : "Dieses Bild ist zu groß.", 4000);
    else toast(info.total > 1 ? "Diese Bilder können nicht gelesen werden." : "Dieses Bild kann nicht gelesen werden.", 4000);
    return true;
  }
  if (!imgAvailable()) { dropSharedMedia(); toast("Bilder werden hier nicht unterstützt."); return true; }
  const files = [];
  try {
    for (let i = 0; i < info.count; i++) {
      const b = String(n.sharedMediaItem(i) || "");
      if (!b) throw new Error("weg");
      files.push(new File([ub64(b)], "geteilt-" + (i + 1) + ".jpg", { type: "image/jpeg" }));
    }
  } catch (e) { files.length = 0; }
  finally { dropSharedMedia(); }   // Android hält danach nichts mehr
  if (!files.length) { toast("Die geteilte Datei ist nicht mehr lesbar. Bitte noch einmal teilen.", 4000); return true; }
  if (openId || readId) { try { closeNote(); } catch (e) {} }
  if (!$("menuSheet").hidden) { try { closeMenu(); } catch (e) {} }
  showPage("write");
  const skipped = pdf ? 0 : info.total - info.count;   // nicht lesbar, zu groß oder mehr als erlaubt
  imgPick = { list: newImgs, pdf, after: () => {
    refreshNewDraw();
    toast(skipped > 0 ? tr("Geteilt: steht zum Speichern bereit, {n} nicht übernommen", { n: skipped }) : tr("Geteilt: steht zum Speichern bereit"), 3500);
  } };
  shareMediaRun = true;
  onImgFiles({ files, value: "" }).catch(() => {}).finally(() => { shareMediaRun = false; });
  return true;
}
window.chiffreShared = () => { if (key) { applyShared(); applySharedMedia(); } };
function takeOpen() { try { const n = window.ChiffreNative; return n && typeof n.takeOpen === "function" ? String(n.takeOpen() || "") : ""; } catch (e) { return ""; } }
window.chiffreOpen = () => {   // App war offen (eine offene Notiz bleibt offen); sonst holt enterApp es nach dem Entsperren ab
  if (!key) return;
  const t = takeOpen();
  if ((t !== "notes" && t !== "warn") || openId || readId) return;
  showPage("notes");
  if (t === "warn") openFirstWarned();
};
// Öffnet Chiffre auf "Schreiben", steht der Cursor im Textfeld und die Tastatur ist offen: gleich losschreiben
function writeReady() {
  setTimeout(() => {
    if (!key || curPage !== "write" || openId || readId || !$("menuSheet").hidden) return;
    const c = $("composer"); if (!c || c.offsetParent === null) return;
    try { c.focus({ preventScroll: true }); const e = c.value.length; c.setSelectionRange(e, e); } catch (e) {}
    const n = window.ChiffreNative;
    try { if (n && typeof n.showKeyboard === "function") n.showKeyboard(); } catch (e) {}
  }, 250);
}
async function createVault(pw) {   // neuer Tresor mit Beispielnotiz
  meta = await freshMeta();
  key = await keyFor(pw, meta);
  try { if (!localStorage.getItem("chiffre.mode")) localStorage.setItem("chiffre.mode", "simple"); } catch (e) {}
  try { refreshThemeButtons(); } catch (e) {}   // Schalter "Erweiterte Funktionen" gleich richtig anzeigen, nicht erst nach einem Neustart
  try { refreshMore(); } catch (e) {}
  const now = Date.now();
  notes = [{ id: uid(), text: tr("Beispielnotiz: Diese Notiz läuft in 7 Tagen ab. Dann fragt Chiffre, ob du sie verlängern oder löschen willst. Du kannst sie jederzeit löschen."), created: now, expires: now + 7 * DAY }];
  await persist();
}
async function onNoLockStart() {   // Einrichten ohne Passwort
  const n = nlNative(); if (!n || loadVault()) return;
  const btn = $("nlStart"), msg = $("lockMsg");
  msg.textContent = ""; btn.disabled = true; lockAnim(true);
  try {
    const secret = nlSecret();
    if (!n.noLockSet("vault", secret)) { msg.textContent = tr("Der Schlüsselspeicher des Geräts ist nicht verfügbar. Lege ein Passwort fest."); return; }
    await createVault(secret);
    lsSet("chiffre.nolock", "1"); markPw();
    await lockFinish();
    enterApp();
  } catch (err) {
    try { n.noLockClear("vault"); } catch (x) {}
    try { localStorage.removeItem("chiffre.nolock"); localStorage.removeItem(STORE_KEY); } catch (x) {}
    key = null; notes = []; msg.textContent = err && (err.kdf || err.code === "store") ? err.message : tr("Das hat nicht geklappt.");
  } finally { btn.disabled = false; lockAnim(false); }
}
async function nlOpen() {   // ohne Passwort: beim Start und nach jedem Sperren gleich wieder öffnen
  const n = nlNative(); if (!n || !noLock() || !loadVault() || key) return;
  const secret = (() => { try { return String(n.noLockGet("vault") || ""); } catch (e) { return ""; } })();
  if (secret) {
    let ok = false;
    try { ok = await unlockWithPassword(secret); } catch (e) {}
    if (ok || key) return;
  }
  $("lockForm").hidden = false; $("resetBtn").hidden = false;
  $("lockTitle").textContent = tr("Tresor entsperren");
  $("lockLead").textContent = tr("Der gespeicherte Schlüssel lässt sich auf diesem Gerät nicht lesen. Stelle eine Sicherung wieder her oder lösche den Tresor.");
}
async function onLockSubmit(e) {
  e.preventDefault();
  const pw = $("pw").value, vault = loadVault(), btn = $("lockSubmit"), gen = lockGen;
  let migrated = false, reseal = "";
  $("lockMsg").textContent = "";
  btn.disabled = true;
  const label = btn.textContent;
  btn.textContent = tr("Einen Moment …");
  lockAnim(true);
  try {
    if (vault) {
      if (/^[0-9]{4,8}$/.test(pw) && duressOn() && await duressMatch(pw)) { duressWipe(); return; }
      const r = await unsealPw(pw, vault);
      if (!r) { failedPassword(); return; }
      key = r.k; meta = metaOf(vault); notes = cleanNotes(r.data);
      migrated = await migrateKdf(r.pw);
      if (lsGet("chiffre.bioReseal")) reseal = r.pw;   // die Schreibweise, die wirklich passt
    } else {
      if (Array.from(pw).length < PW_MIN) { $("lockMsg").textContent = tr("Mindestens {n} Zeichen.", { n: PW_MIN }); return; }
      if (pw !== $("pw2").value) { $("lockMsg").textContent = tr("Die Passwörter stimmen nicht überein."); return; }
      await createVault(pw);
    }
    markPw(); lsDel("chiffre.bioLocked"); lsDel("chiffre.codeFails");
    await lockFinish();
    if (gen !== lockGen) { lock(); return; }   // inzwischen gesperrt (App verlassen): nicht öffnen
    enterApp();
    if (migrated) toast(migrated);
    if (reseal) bioReseal(reseal);
    reseal = "";
  } catch (err) {
    if (err && (err.kdf || err.code === "store")) { key = null; notes = []; meta = null; }
    $("lockMsg").textContent = err && (err.kdf || err.code === "store") ? err.message : tr("Dein Browser unterstützt die Verschlüsselung eventuell nicht.");
  } finally {
    btn.disabled = false; btn.textContent = loadVault() ? tr("Entsperren") : tr("Tresor anlegen"); lockAnim(false);
  }
}
function failedPassword() {
  haptic("reject"); lockShake();
  const limit = wipeAfter();
  if (limit === 0) { $("lockMsg").textContent = tr("Falsches Passwort."); return; }
  const n = failCount() + 1;
  lsSet("chiffre.fails", n);
  if (n >= limit) {
    wipeVault();
    try { if (bioNative()) window.ChiffreNative.disableBiometric(); } catch (e) {}
    showLock();
    $("lockMsg").textContent = tr("Zu viele falsche Passwörter. Der Tresor wurde gelöscht.");
    return;
  }
  const left = limit - n;
  $("lockMsg").textContent = left === 1 ? tr("Falsches Passwort. Noch 1 Versuch, dann wird der Tresor gelöscht.") : tr("Falsches Passwort. Noch {n} Versuche, dann wird der Tresor gelöscht.", { n: left });
}
function wipeWordOk(id) {
  const w = $(id || "wipeWord").value.trim().toUpperCase();
  return w === "LÖSCHEN" || w === "LOESCHEN" || w === "DELETE";
}
function onReset() {
  // Nur der Dialog öffnet sich. Gelöscht wird erst nach dem eingetippten Wort.
  $("restoreBox").hidden = true;
  $("wipeBox").hidden = false;
  $("wipeWord").value = ""; $("wipeGo").disabled = true;
  $("wipeWord").focus();
}
function onWipe(e) {
  e.preventDefault();
  if (!wipeWordOk()) return;
  wipeVault();
  try { if (bioNative()) window.ChiffreNative.disableBiometric(); } catch (err) {}
  showLock(); toast("Tresor gelöscht");
}

// Ohne Passwort gibt es keinen Sperrbildschirm mit „Tresor löschen“, deshalb steht es dort in den Einstellungen
function nlWipeReset() { $("nlWipeBox").hidden = true; $("nlWipeBtn").hidden = false; $("nlWipeWord").value = ""; $("nlWipeGo").disabled = true; }
function onNlWipe(e) {
  e.preventDefault();
  if (!wipeWordOk("nlWipeWord")) return;
  key = null;   // laufendes Speichern scheitert ab hier, statt den Tresor neu anzulegen
  wipeVault();
  try { if (bioNative()) window.ChiffreNative.disableBiometric(); } catch (err) {}
  nlWipeReset();
  wipingNow = true; try { lock(); } finally { wipingNow = false; }   // ohne automatische Sicherung beim Sperren
  toast("Tresor gelöscht");
}

/* Erinnerung (nur in der Android-App) */
// Schlummern und Erledigen aus der Android-Meldung übernehmen. Android merkt sich nur "Termin t → neuer Zeitpunkt s" (s = 0: erledigt),
// hier wird daraus die passende Notiz: gleicher offener Termin, bei einer Serie auch ein späterer Termin derselben Serie.
function remindHits(n, t) {
  if (!hasRemind(n) || n.remindDone || n.done || n.remind > t) return false;
  if (n.remind === t) return true;
  if (!n.repeat) return false;
  let x = n.remind; const b = Number.isFinite(n.rbase) ? n.rbase : n.remind;
  for (let k = 0; k < 800 && x < t; k++) x = repeatNext(b, n.repeat, x);
  return x === t;
}
function applySnoozed(csv, now) {
  let changed = 0, last = 0;
  for (const part of String(csv || "").split(",")) {
    const i = part.indexOf(":"); if (i <= 0) continue;
    const t = Number(part.slice(0, i)), v = Number(part.slice(i + 1));
    if (!(t > 0) || !(v >= 0)) continue;
    for (const n of notes) {
      if (!remindHits(n, t)) continue;
      if (v > 0) { n.remind = v; delete n.remindDone; guardExpiry(n); last = v; }
      else if (n.repeat) advanceRepeat(n, Math.max(now, t));
      else n.remindDone = true;
      changed++;
    }
  }
  return { changed, last };
}
function takeSnoozed() {
  const nat = window.ChiffreNative;
  if (!key || !nat || typeof nat.takeSnoozed !== "function") return false;
  let csv = ""; try { csv = String(nat.takeSnoozed() || ""); } catch (e) { return false; }
  if (!csv) return false;
  const r = applySnoozed(csv, Date.now());
  if (!r.changed) return false;
  persist().then(() => { if (openId === null) render(); if (r.last) toast(tr("Später erinnert: {when}", { when: whenLabel(r.last) })); }).catch(() => toast("Speichern fehlgeschlagen."));   // offener Editor bleibt, wie er ist
  return true;
}
function syncExpiry(force) {
  const n = window.ChiffreNative;
  if (!n || typeof n.setExpiries !== "function") return;
  takeSnoozed();
  const now = Date.now();
  if (key && typeof n.clearRemind === "function" && !notes.some(x => isDue(x, now))) { try { n.clearRemind(); } catch (e) {} }   // in der App erledigt: die stehende Meldung verschwindet
  // "e" = Ablauf einer Notiz, bei der du entscheidest; "w" = Vorwarnung vor dem automatischen Löschen; "r" = Erinnerung an eine Notiz
  const items = [];
  for (const x of notes) {
    if (hasRemind(x) && !x.remindDone && !x.done) {
      if (x.remind > now && x.expires > x.remind) items.push([x.remind, "r"]);
      if (x.repeat) {   // Serie: die nächsten Termine im Voraus, solange die Notiz noch da ist
        let t = Math.max(now, x.remind);
        for (let k = 0; k < repeatAhead(x.repeat); k++) { t = repeatNext(Number.isFinite(x.rbase) ? x.rbase : x.remind, x.repeat, t); items.push([t, "r"]); }   // der Ablauf wandert mit der Serie (keepSeries)
      }
    }
    if (isNever(x) || seriesActive(x)) continue;   // eine laufende Serie läuft nicht ab: keine Ablauf-Meldung
    if (autoDel(x)) { const t = x.expires - warnMs(); if (t > now) items.push([t, "w"]); }   // gesperrt: Ablauf-Meldung statt Vorwarnung
    else if (x.expires > now) items.push([x.expires, "e"]);
  }
  items.sort((a, b) => a[0] - b[0]);
  const csv = items.slice(0, 500).map(([t, k]) => k + t).join(",");
  if (force || csv !== lastExp) { try { n.setExpiries(csv); lastExp = csv; } catch (e) {} }
  refreshRemindStatus();
}
function initReminders() {
  const n = window.ChiffreNative;
  if (!n || typeof n.setReminders !== "function") return;
  $("remindNative").hidden = false; $("remindWebNote").hidden = true;
  const t = $("remindToggle");
  try { t.checked = !!n.remindersEnabled(); } catch (e) {}
  t.addEventListener("change", () => { try { n.setReminders(t.checked); } catch (e) { t.checked = false; } try { refreshMorning(); } catch (e) {} });
  if (typeof n.setRemindAlarm === "function") {
    $("alarmWrap").hidden = false;
    const a = $("alarmToggle");
    try { a.checked = !!n.remindAlarm(); } catch (e) {}
    a.addEventListener("change", () => { try { n.setRemindAlarm(a.checked); } catch (e) { a.checked = false; } });
  }
  initMorning(n);
  if (typeof n.openRemindSound === "function") {
    $("remindSound").hidden = false;
    $("remindSound").addEventListener("click", () => { try { n.openRemindSound(); } catch (e) {} });
  }
  const sel = $("warnSel");
  sel.value = String(warnMs() / 3600000);
  sel.addEventListener("change", () => {
    try { localStorage.setItem("chiffre.warnHours", sel.value); } catch (e) {}
    syncExpiry(true);
  });
  window.chiffreReminderState = (on, denied) => {
    t.checked = !!on;
    try { refreshMorning(); } catch (e) {}
    if (denied) toast("Benachrichtigungen sind nicht erlaubt. Erlaube sie in den Android-Einstellungen.");
    if (on) syncExpiry(true);
    refreshRemindStatus();
    try { refreshSetSums(); } catch (e) {}   // Zusammenfassung "Benachrichtigungen" nachziehen, falls Android die Erlaubnis verweigert hat
  };
  refreshRemindStatus();
}
/* Morgen-Überblick (nur Android, in beiden Modi): Uhrzeit und Wochentage wie beim Wecker */
function refreshMorning() {
  const n = window.ChiffreNative, w = $("morningWrap");
  if (!w) return;
  w.hidden = !(n && typeof n.setMorning === "function" && $("remindToggle").checked);   // auch in Einfach: gehört zum Kern "nichts vergessen"   // zählt aus den Erinnerungszeiten: ohne Benachrichtigungen nicht sinnvoll
}
function initMorning(n) {
  if (typeof n.setMorning !== "function") return;
  const tg = $("morningToggle"), tm = $("morningTime"), box = $("morningDays"), opts = $("morningOpts");
  let on = false, min = 450, days = 127;
  const read = () => { try { const p = String(n.morningState() || "").split(";"); on = p[0] === "1"; min = +p[1] || 0; days = +p[2]; return +p[3] || 0; } catch (e) { return 0; } };
  read();
  if (!Number.isFinite(days)) days = 127;
  const showNext = () => {   // was Android wirklich gestellt hat, nicht was wir glauben
    const el = $("morningNext"); if (!el) return;
    const next = read();
    if (!on) { el.textContent = ""; return; }
    el.textContent = next
      ? tr("Nächster Überblick: {when}", { when: new Date(next).toLocaleString(locale(), { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }) })
      : tr("Kein Überblick gestellt. Sind die Benachrichtigungen an?");
  };
  const pad = v => String(v).padStart(2, "0");
  const show = () => {
    tg.checked = on; opts.hidden = !on;
    tm.value = pad(Math.floor(min / 60)) + ":" + pad(min % 60);
    box.querySelectorAll(".chip").forEach(b => b.setAttribute("aria-pressed", String(!!(days & (1 << +b.dataset.d)))));
  };
  const save = () => { try { n.setMorning(on && days !== 0, min, days); } catch (e) {} showNext(); };
  tg.addEventListener("change", () => { on = tg.checked; if (on && !days) days = 127; save(); show(); });
  tm.addEventListener("change", () => {
    const m = /^(\d{1,2}):(\d{2})/.exec(tm.value || "");
    if (!m) { show(); return; }
    min = Math.min(1439, (+m[1]) * 60 + (+m[2])); save();
  });
  box.addEventListener("click", ev => {
    const b = ev.target.closest(".chip"); if (!b) return;
    days ^= 1 << +b.dataset.d;
    if (!days) { on = false; days = 0; }
    save(); show();
  });
  show(); showNext(); refreshMorning();
}
/* Zeigt, welcher Termin in der Android-Hülle gespeichert ist */
function refreshRemindStatus() {
  const n = window.ChiffreNative, el = $("remindNext");
  if (!n || typeof n.reminderStatus !== "function") { el.hidden = true; return; }
  let s = "";
  try { s = String(n.reminderStatus() || ""); } catch (e) {}
  const [on, next, count, allowed, exact] = s.split(";");
  let text;
  if (on !== "1") text = tr("Die Erinnerung ist aus.");
  else if (allowed !== "1") text = tr("Benachrichtigungen sind in Android ausgeschaltet. Erlaube sie in den Android-Einstellungen.");
  else if (!next) text = tr("Nächste Erinnerung: keine geplant.");
  else {
    const when = new Date(Number(next.slice(1))).toLocaleString(locale(),
      { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
    text = tr("Nächste Erinnerung: {when} Uhr ({kind}). Geplant insgesamt: {count}.", { when, kind: tr(next[0] === "w" ? "Vorwarnung vor dem Löschen" : next[0] === "r" ? "Erinnerung an eine Notiz" : "Ablauf"), count });
    if (exact === "0") text += " " + tr("Android erlaubt keine genauen Alarme, Benachrichtigungen können sich um Stunden verspäten.");
  }
  el.hidden = false;
  el.textContent = text;
  refreshRemindHint();
}
function refreshRemindHint() {
  const el = $("remindHint"); if (!el) return;
  const n = window.ChiffreNative;
  let text = tr("Ohne die Android-App steht die Notiz oben, sobald du Chiffre öffnest. Eine Benachrichtigung gibt es dort nicht.");
  if (n && typeof n.reminderStatus === "function") {
    let s = "";
    try { s = String(n.reminderStatus() || ""); } catch (e) {}
    const [on, , , allowed] = s.split(";");
    text = (on === "1" && allowed === "1")
      ? tr("Die Benachrichtigung zeigt keinen Inhalt. Die Notiz steht dann oben, sobald du Chiffre öffnest.")
      : tr("Benachrichtigungen sind aus. Einschalten unter Einstellungen > Benachrichtigungen. Die Notiz steht trotzdem oben, sobald du Chiffre öffnest.");
  }
  el.textContent = text;
}

/* Seiten: Schreiben und Notizen */
let curPage = "write";
/* Suchleiste und Schlagwörter blenden beim Hinunterscrollen aus und beim Hinaufscrollen wieder ein (ohne Layoutsprung) */
let fbY = 0;
function filterKeep() { return !!(searchQ || tagQ || document.activeElement === $("searchBox")); }
function onFilterScroll() {
  if (curPage !== "notes") return;
  const y = window.scrollY, dy = y - fbY; fbY = y;
  const fb = $("filterBar");
  if (filterKeep() || y < 80 || dy < -8) fb.classList.remove("away");
  else if (dy > 8 && y > 160) fb.classList.add("away");
}
/* Schreiben-Seite als Vollseite: die Bedienung sitzt oben und unten, die bekannten Felder arbeiten im Hintergrund weiter */
let writerHist = null;
function writerText() { return ($("titleNew").value.trim() ? $("titleNew").value.trim() + "\n" : "") + $("composer").value; }
function expiryMetaText() {
  if (chosen.never) return tr("Ohne Ablauf");
  if (chosen.custom) { const v = $("customDate").value; return v ? tr("Läuft am {date} ab", { date: expWhen(customExpiry(v)) }) : tr("Eigene Zeit"); }
  return tr("Läuft in {d} ab", { d: tr(chosen.label === "3 Monate" ? "3 Monaten" : chosen.label) });   // Wortlaut wie auf den Karten
}
function expiryMetaFull() {
  return expiryMetaText() + (!chosen.never && $("autoNew").checked ? " · " + tr("löscht automatisch") : "") + (advMode() && newBurn ? " · " + tr("Lese-und-weg") : "");
}
function refreshWriterUI() {
  const m = $("wMeta"); if (!m) return;
  $("wMetaExp").lastChild.textContent = expiryMetaFull();
  const rt = fromLocalInput($("remindNew").value);
  $("wBell").lastChild.textContent = rt ? tr("Erinnerung {when}", { when: whenLabel(rt) }) : tr("keine Erinnerung");
  $("wPin").setAttribute("aria-pressed", String($("pinNew").checked));
  $("wBell").setAttribute("aria-pressed", String(!!rt));
  if ($("wBellTop")) $("wBellTop").setAttribute("aria-pressed", String(!!rt));
  $("wSave").disabled = $("addBtn").disabled;
}
function setExpiry(c) {
  chosen = c;
  if (c.never) { lsSet("chiffre.expiry", "never"); $("customWrap").hidden = true; $("autoWrap").hidden = true; }
  else if (c.custom) { $("customWrap").hidden = false; $("autoWrap").hidden = false; }
  else { lsSet("chiffre.expiry", c.label); $("customWrap").hidden = true; $("autoWrap").hidden = false; }
  buildChips();
}
function expiryPanel() {
  return () => {
    // Das Fenster bleibt nach der Wahl offen: Ablaufzeit und "automatisch löschen" lassen sich in einem Zug einstellen, "Fertig" schließt
    const box = h("div", { class: "chips" });
    const cb = h("input", { type: "checkbox" }); cb.checked = $("autoNew").checked;
    cb.addEventListener("change", () => { $("autoNew").checked = cb.checked; refreshMore(); });
    const autoRow = h("label", { class: "check", style: "margin-top:12px" }, cb, tr("Nach Ablauf automatisch löschen"));
    const pick = c => { setExpiry(c); refreshMore(); fill(); };
    const fill = () => {
      const chips = options.map(([label, days]) => h("button", { class: "chip", type: "button", "aria-pressed": String(!chosen.custom && !chosen.never && chosen.days === days), onclick: () => pick({ label, days }) }, tr(label)));
      // "Eigene Zeit": Datum und Uhrzeit frei wählen
      chips.push(ownTimeChip(chosen.custom ? customExpiry($("customDate").value) : 0, t => { $("customDate").value = toLocalInput(t); pick({ custom: true }); }, chosen.custom));
      chips.push(h("button", { class: "chip", type: "button", "aria-pressed": String(!!chosen.never), onclick: () => pick({ never: true }) }, tr("Ohne Ablauf")));
      box.replaceChildren(...chips);
      autoRow.hidden = !!chosen.never;
    };
    fill();
    return h("div", { class: "act-body" }, box, autoRow,
      advMode() ? burnSection(() => newBurn, v => { newBurn = v; refreshMore(); }, () => setTimeout(() => openActions(tr("Ablauf ändern"), [], expiryPanel()), 0)) : null);
  };
}
function clearDraft() {
  dropDraft();
  newLinks = []; refreshNewLinks();
  $("composer").value = ""; $("titleNew").value = ""; newDraw = null; revokeUrls(newImgs); newImgs = []; refreshNewDraw();
  $("autoNew").checked = false; $("pinNew").checked = false; newBurn = "";
  resetRemindUI(); setNewColor("");
  refreshNewDraw(); if (writerHist) writerHist.reset();
  refreshMore();
}
function buildWriter() {
  const pg = $("pageWrite"), panel = pg && pg.querySelector(".panel"); if (!panel) return;
  pg.querySelectorAll(".w-new").forEach(e => e.remove());
  if (!writerHist) writerHist = makeHistory($("titleNew"), $("composer"));
  writerHist.undo.setAttribute("aria-label", tr("Rückgängig")); writerHist.redo.setAttribute("aria-label", tr("Wiederholen"));
  const mk = (icon, label, fn, extra) => h("button", Object.assign({ class: "btn icon", type: "button", "aria-label": tr(label), onclick: fn }, extra || {}), svgIcon(icon));
  // Zeile unter dem Titel: Ablauf und Erinnerung, jeweils antippbar; der Stand ist immer sichtbar. Dazu oben eine Glocke wie in der
  // geöffneten Notiz (seit 1.45.94), damit Schreiben und Bearbeiten oben gleich aussehen. Beide öffnen dasselbe Fenster.
  const openRemind = () => openActions(tr("Erinnern am"), [], remindPanel(null, (ts, rp) => {
    if (ts > 0 && ts <= Date.now()) { toast("Die Erinnerung liegt in der Vergangenheit."); return; }
    newRepeat = ts > 0 ? cleanRepeat(rp) : "";
    const r = $("remindNew"); r.value = ts > 0 ? toLocalInput(ts) : ""; $("remindChips")._custom = undefined;
    r.dispatchEvent(new Event("input", { bubbles: true }));
    if (!document.querySelector(".act:not(.closing) .act-panel")) toast(ts > 0 ? tr("Erinnerung: {when}", { when: whenLabel(ts) }) : "Erinnerung entfernt");
  }, !!fromLocalInput($("remindNew").value), fromLocalInput($("remindNew").value), newRepeat));
  const bell = h("button", { class: "w-meta-part", type: "button", id: "wBell", "aria-pressed": "false", onclick: openRemind }, svgIcon("bell"), h("span", null, ""));
  const bellTop = mk("bell", "Erinnerung", openRemind, { id: "wBellTop", "aria-pressed": "false" });
  const pin = mk("pin", "Oben anheften", () => { const b = $("pinNew"); b.checked = !b.checked; b.dispatchEvent(new Event("change", { bubbles: true })); refreshMore(); }, { id: "wPin", "aria-pressed": "false" });
  const save = h("button", { class: "btn small primary", type: "button", id: "wSave", disabled: "", onclick: () => $("addBtn").click() }, tr("Speichern"));
  // Oben links "Notizen" mit Symbol statt eines Pfeils (seit 1.45.93): Wer neu ist, sieht, wo die Notizen liegen. "Zurück"
  // sagte das nicht und ließ fürchten, der angefangene Text gehe verloren. Ohne eigene Animation, er gleitet mit der Kopfleiste.
  const back = h("button", { class: "btn w-notes", type: "button", id: "wBack", onclick: () => showPage("notes") }, svgIcon("back"), h("span", { class: "w-notes-l" }, tr("Notizen")));   // Pfeil mit Aufschrift wie oben links in der Notiz (seit 1.45.94; vorher das Blatt-Symbol des alten Reiters)
  back.append(h("span", { class: "badge w-badge", id: "wBadge", hidden: "" }));   // wartende Notizen (abgelaufen, fällig): dieselbe Zahl wie am Reiter "Notizen"
  const head = h("div", { class: "w-head w-new", id: "wHead" }, back, h("span", { class: "w-head-r" }, bellTop, pin, save));
  const meta = h("div", { class: "w-meta w-new", id: "wMeta" },
    h("button", { class: "w-meta-part", type: "button", id: "wMetaExp", onclick: () => openActions(tr("Ablauf ändern"), [], expiryPanel()) }, svgIcon("hourglass"), h("span", null, "")),
    bell);
  const hasDraft = () => writerText().trim() || newDraw || newImgs.length;
  const menu = () => [
    { icon: "hourglass", label: tr("Ablauf ändern"), keepKb: true, panel: expiryPanel() },
    { icon: "palette", label: tr("Farbe ändern"), keepKb: true, panel: () => h("div", { class: "act-body" }, colorPicker(newColor, c => setNewColor(c), tr("Farbe der neuen Notiz"))) },
    { icon: "copy", label: tr("Kopieren"), run: () => copyNote(writerText()) },
    advMode() && ckNeedsSort($("composer").value) ? { icon: "list", label: tr("Erledigte nach unten sortieren"), run: () => ckTextOp($("composer"), ckSortDone) } : null,   // wie in den Notizen nur in Erweitert
    ckHasDone($("composer").value) ? { icon: "undo", label: tr("Alle Haken entfernen"), run: () => ckTextOp($("composer"), l => ckUncheckAll(l, null)) } : null,
    $("composer").value.split("\n").some(ckDone) ? { icon: "trash", label: tr("Erledigte Punkte löschen"), run: () => ckTextOp($("composer"), ckDropDone) } : null,
    hasDraft() ? { icon: "undo", label: tr("Entwurf verwerfen"), run: () => clearDraft() } : null,
    { icon: "menu", label: tr("Einstellungen"), run: () => openMenu() },   // das Zahnrad oben ist hinter der Kopfleiste der Schreiben-Seite verdeckt
    noLock() ? null : { icon: "lock", label: tr("Tresor sperren"), run: () => { lock(); } }
  ].filter(Boolean);
  const bar = h("div", { class: "w-bar w-new", id: "wBar" },
    h("span", { class: "w-bar-l" },
      mk("plus", "Hinzufügen", () => openActions(tr("Hinzufügen"), [
        { icon: "image", label: tr("Bild"), run: () => { $("imgNew").click(); } },
        { icon: "photo", label: tr("Foto"), run: () => { $("camNew").click(); } },
        pdfOk() ? { icon: "pdf", label: tr("PDF"), run: () => { pickPdf(newImgs, refreshNewDraw); } } : null,
        { icon: "brush", label: tr(newDraw ? "Zeichnung bearbeiten" : "Zeichnen"), run: () => { $("drawNew").click(); } },
        advMode() ? linkMenuItem(null, newLinks, onNewLinkPicked) : null,
        advMode() ? { icon: "qr", label: tr("QR-Notiz öffnen"), panel: () => cf1OpenPanel("") } : null])),
      mk("list", "Checkliste", () => $("ckNew").click())),
    h("span", { class: "w-bar-m" }, writerHist.undo, writerHist.redo),
    h("span", { class: "w-bar-r" }, mk("more", "Mehr", () => openActions(tr("Mehr"), menu()), { "aria-haspopup": "dialog" })));
  pg.insertBefore(head, panel);
  panel.querySelector(".title-wrap").after(meta);
  const tools = ckTools($("composer")); tools.classList.add("w-new");
  const hint = timeHint($("composer"), () => fromLocalInput($("remindNew").value), ts => {
    newRepeat = "";
    const r = $("remindNew"); r.value = toLocalInput(ts); $("remindChips")._custom = undefined;
    r.dispatchEvent(new Event("input", { bubbles: true }));
    toast(tr("Erinnerung: {when}", { when: whenLabel(ts) }));
  });
  hint.classList.add("w-new");
  pg.append(hint, tools, bar);
  refreshWriterUI();
}
function initWriter() {
  buildWriter();
  new MutationObserver(refreshWriterUI).observe($("addBtn"), { attributes: true, attributeFilter: ["disabled"] });
  const keep = e => {
    const b = e.target.closest && e.target.closest(".w-head button, .w-bar button, .w-meta");
    const a = document.activeElement;
    if (b && a && (a.tagName === "TEXTAREA" || (a.tagName === "INPUT" && a.type !== "checkbox"))) e.preventDefault();
  };
  $("pageWrite").addEventListener("pointerdown", keep);
  $("pageWrite").addEventListener("mousedown", keep);
}
// Seitenwechsel Schreiben <-> Notizen: beide Seiten gleiten zusammen (die alte hinaus, die neue herein)
let glideAnims = null, glided = false, resizedWhileGliding = false, kbCheckFn = null, glidePin = null, kbFullH = 0, pinTimer = 0;   // glided: die Tastatur und das Vermessen der Liste warten, bis die Seiten angekommen sind
function unpinOpenNote() {
  if (!glidePin) return;
  const { li, pn } = glidePin; glidePin = null;
  pn.style.position = "";
  ["position", "inset", "top", "left", "width", "height"].forEach(k => { li.style[k] = ""; });
}
function releasePin(force) {
  // Geht die Tastatur beim Ankommen noch zu, bleibt die Notiz in voller Höhe stehen: ihre untere Leiste springt dann nicht
  // bei jedem Zwischenschritt der Tastatur, sondern wartet an ihrem endgültigen Platz.
  if (!glidePin) return;
  if (!force && kbFullH && window.innerHeight < kbFullH - 2) {
    glidePin.hold = true;
    clearTimeout(pinTimer); pinTimer = setTimeout(() => releasePin(true), 900);
    return;
  }
  clearTimeout(pinTimer);
  unpinOpenNote();
}
function pinOpenNote() {
  // Eine gleitende Seite hat eine Transformation: darin bezieht sich "fixed" auf die Seite, nicht auf den Bildschirm.
  // Die offene Notiz behält darum ihre Bildschirmmaße als feste Werte in der Seite, solange sie gleitet.
  unpinOpenNote();
  const pn = $("pageNotes"), li = openSheet();
  if (!li || !pn || pn.hidden) return;
  const r = li.getBoundingClientRect(), pr = pn.getBoundingClientRect();
  pn.style.position = "relative";
  const full = r.height >= window.innerHeight - 1 ? Math.max(r.height, kbFullH) : r.height;   // eine Vollbild-Notiz steht gleich in der Höhe, die sie ohne Tastatur hat
  Object.assign(li.style, { position: "absolute", inset: "auto", top: Math.round(r.top - pr.top) + "px", left: Math.round(r.left - pr.left) + "px", width: Math.round(r.width) + "px", height: Math.round(full) + "px" });
  glidePin = { li, pn };
}
function refitPinnedNote() {   // geht die Tastatur beim Gleiten zu, wird das Fenster höher: die festgesetzte Notiz wächst mit
  if (!glidePin) return;
  const { li, pn } = glidePin, pr = pn.getBoundingClientRect();
  Object.assign(li.style, { top: Math.round(-pr.top) + "px", height: Math.max(window.innerHeight, kbFullH) + "px" });
  if (glidePin.hold) releasePin();
}
/* Die volle Farbe, die eine Glasleiste über einfarbigem Grund zeigt (seit 1.45.91): ihre Farbe (zu 72 % deckend) über dem
   Grund, den der Weichzeichner sättigt (saturate(1.3), Farbmatrix wie bei den CSS-Filtern in sRGB). Weichzeichnen ändert an
   einfarbigem Grund nichts. In Chromium nachgemessen: höchstens 1 Stufe Abweichung. Null, wenn sich nichts sicher sagen lässt. */
function parseCss(c) {
  let m = /^rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)$/.exec(c || "");
  if (m) return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
  m = /^color\(srgb ([\d.e-]+) ([\d.e-]+) ([\d.e-]+)(?: \/ ([\d.]+))?\)$/.exec(c || "");
  if (m) return [255 * m[1], 255 * m[2], 255 * m[3], m[4] === undefined ? 1 : +m[4]];
  return null;
}
function glassSolid(el) {
  try {
    const cs = getComputedStyle(el), fx = cs.backdropFilter || cs.webkitBackdropFilter || "";
    if (!fx || fx === "none" || /url\(|drop-shadow|hue|invert|sepia|contrast|bright|opacity|grayscale/.test(fx)) return null;
    const bar = parseCss(cs.backgroundColor); if (!bar) return null;
    let p = el.parentElement, bg = null;
    while (p) { const c = parseCss(getComputedStyle(p).backgroundColor); if (c && c[3] > 0) { bg = c; break; } p = p.parentElement; }
    if (!bg || bg[3] < 1) return null;
    const sm = /saturate\(([\d.]+)\)/.exec(fx), s = sm ? +sm[1] : 1;
    const [r, g, b] = bg, k = [[0.213 + 0.787 * s, 0.715 - 0.715 * s, 0.072 - 0.072 * s], [0.213 - 0.213 * s, 0.715 + 0.285 * s, 0.072 - 0.072 * s], [0.213 - 0.213 * s, 0.715 - 0.715 * s, 0.072 + 0.928 * s]];
    const out = k.map((row, i) => { const v = Math.max(0, Math.min(255, row[0] * r + row[1] * g + row[2] * b)); return Math.round(bar[3] * bar[i] + (1 - bar[3]) * v); });
    return "rgb(" + out.join(", ") + ")";
  } catch (e) { return null; }
}
const GLIDE_GLASS = ["wHead", "wBar", "filterBar"];
function glideGlassOn() {   // erst messen (noch Glas), dann umschalten
  const cols = GLIDE_GLASS.map(id => { const el = $(id); return [el, el && el.getClientRects().length ? glassSolid(el) : null]; });
  cols.forEach(([el, c]) => { if (el && c) el.style.setProperty("--glide-bg", c); });
  document.body.classList.add("gliding");
}
function glideGlassOff() {
  document.body.classList.remove("gliding");
  GLIDE_GLASS.forEach(id => { const el = $(id); if (el) el.style.removeProperty("--glide-bg"); });
}
function settlePages() {
  releasePin();
  glideGlassOff();
  if (glideAnims) { glideAnims.forEach(a => { try { a.cancel(); } catch (e) {} }); glideAnims = null; }
  const toNotes = curPage === "notes";
  $("pageWrite").hidden = toNotes; $("pageNotes").hidden = !toNotes;
  document.documentElement.style.overflowX = "";
  $("pageWrite").style.height = ""; $("pageWrite").style.bottom = "";
  if (glided) { glided = false; if (kbCheckFn) kbCheckFn(); if (resizedWhileGliding) { resizedWhileGliding = false; if (!document.querySelector("ul li.note.open")) layoutTiles(); } }
}
function showPage(name) {
  nbarOff();   // die Android-Leiste sofort weg, die der Seite übernimmt (seit 1.46.2)
  if (name === "notes") requestAnimationFrame(tagFade);   // die Breite der Schlagwortzeile steht erst fest, wenn die Liste sichtbar ist
  if (name === curPage) return;
  showPageNow(name);
}
function showPageNow(name) {
  $("filterBar").classList.remove("away"); fbY = 0;
  if (name === curPage) return;
  clearSelection();
  settlePages();
  const toNotes = name === "notes";
  curPage = name;
  document.body.classList.toggle("on-notes", toNotes);   // große Überschrift nur über der Notizliste
  checkBack();
  const inEl = toNotes ? $("pageNotes") : $("pageWrite"), outEl = toNotes ? $("pageWrite") : $("pageNotes");
  const glide = !reducedMotion() && !!inEl.animate && document.body.classList.contains("tidy");
  // Das Feld der Seite, die geht, gibt den Fokus ab: die Tastatur geht zu, und die WebView hängt keine Cursor-Lupe mehr daran
  try { const a = document.activeElement; if (a && a.blur && outEl.contains(a)) a.blur(); else if (glide && a && a.blur) a.blur(); } catch (e) {}
  inEl.hidden = false; outEl.hidden = glide ? false : true;
  if (toNotes) layoutTiles(); else buildRemindChips($("remindChips"), $("remindNew"), null, $("remindField"));
  if (!document.body.classList.contains("tidy")) $("tabWrite").setAttribute("aria-selected", String(!toNotes));   // als Vollseite ist "Schreiben" ein einfacher Knopf (tidyNav)
  $("tabNotes").setAttribute("aria-selected", String(toNotes));
  inEl.classList.remove("from-left", "from-right");
  window.scrollTo(0, 0);
  const focusWriter = () => {
    if (toNotes) return;
    // zurück zum Schreiben: Cursor steht am Ende des begonnenen Textes, Tastatur ist da
    const c = $("composer");
    try { c.focus({ preventScroll: true }); c.setSelectionRange(c.value.length, c.value.length); } catch (e) {}
    const n = window.ChiffreNative;   // Android öffnet die Tastatur bei einem Fokus aus JavaScript nicht von selbst
    try { if (key && n && typeof n.showKeyboard === "function" && curPage === "write") n.showKeyboard(); } catch (e) {}
  };
  if (!glide) {
    void inEl.offsetWidth;
    inEl.classList.add(toNotes ? "from-right" : "from-left");
    focusWriter();
    if (kbCheckFn) kbCheckFn();
    return;
  }
  const dir = toNotes ? 1 : -1, opt = { duration: 340, easing: EASE };
  document.documentElement.style.overflowX = "hidden";
  // Die gehende Schreiben-Seite behält ihre Größe, auch wenn die Tastatur währenddessen zugeht (sonst springt ihr Inhalt mitten im Gleiten)
  if (outEl === $("pageWrite")) { const r = outEl.getBoundingClientRect(); outEl.style.height = Math.round(r.height) + "px"; outEl.style.bottom = "auto"; }
  glided = true;
  glideGlassOn();   // Glasleisten während des Gleitens ohne Weichzeichner, in der Farbe, die sie gerade zeigen (siehe index.html)
  pinOpenNote();
  const dist = n => glidePin ? n * window.innerWidth + "px" : n * 100 + "%";   // mit offener Notiz (volle Bildschirmbreite) gleitet alles eine Bildschirmbreite weit, sonst blitzt ihr Rand auf
  const aIn = inEl.animate([{ transform: "translateX(" + dist(dir) + ")" }, { transform: "none" }], opt);
  const aOut = outEl.animate([{ transform: "none" }, { transform: "translateX(" + dist(-dir) + ")" }], Object.assign({ fill: "forwards" }, opt));
  const mine = [aIn, aOut]; glideAnims = mine;
  aOut.onfinish = () => { if (glideAnims !== mine) return; settlePages(); focusWriter(); };
}
function initSmoothDetails() {
  // "Weitere Optionen" klappt weich auf und zu (in Karten gleiten die Nachbarn mit, auf der Schreiben-Seite gleitet der Inhalt)
  document.addEventListener("click", e => {
    const sum = e.target && e.target.closest ? e.target.closest("details.more > summary") : null;
    if (!sum || reducedMotion() || sum.closest("#menuSheet")) return;   // Einstellungen: initPanelGlide
    const d = sum.parentElement, body = d.querySelector(":scope > .more-body");
    if (!body || !body.animate) return;
    e.preventDefault();
    if (d.closest("li.note")) {
      smoothly(() => { d.open = !d.open; layoutTiles(); });
    } else if (!d.open) {
      d.open = true;
      const hgt = body.offsetHeight;
      body.animate([{ height: "0px", opacity: 0, overflow: "hidden" }, { height: hgt + "px", opacity: 1, overflow: "hidden" }], { duration: 300, easing: EASE });
    } else {
      const hgt = body.offsetHeight;
      body.animate([{ height: hgt + "px", opacity: 1, overflow: "hidden" }, { height: "0px", opacity: 0, overflow: "hidden" }], { duration: 200, easing: EASE }).onfinish = () => { d.open = false; };
    }
  });
}
function initPanelGlide() {
  // Bereiche in den Einstellungen (auch die kleinen darin) klappen weich auf und zu. Flüssig, weil nichts Bild für Bild
  // neu gesetzt wird: Der Bereich steht sofort in voller Größe und wird über eine Maske aufgedeckt (clip-path), die
  // Bereiche darunter gleiten per Verschiebung an ihren Platz (transform). Beides rechnet der Grafikchip.
  const followers = (d, stop) => {
    const out = [];
    for (let el = d; el && el !== stop; el = el.parentElement)
      for (let s = el.nextElementSibling; s; s = s.nextElementSibling) if (s.getClientRects().length) out.push(s);
    return out;
  };
  document.addEventListener("click", e => {
    const sum = e.target && e.target.closest ? e.target.closest("#menuSheet details > summary") : null;
    if (!sum || reducedMotion()) return;
    const d = sum.parentElement;
    if (!d.animate || d.closest("li.note")) return;
    if (d.matches("#menuSheet .setcard > details.panel")) return;   // Bereiche öffnen sich seit 1.45.98 als eigene Seite (openSub)
    e.preventDefault();
    const stop = $("menuSheet"), busy = !!d._glide, opening = busy ? !!d._closing : !d.open;
    const fol = followers(d, stop);
    const top0 = fol.map(f => f.getBoundingClientRect().top);   // jetzige Lage, mitten im Gleiten samt Verschiebung
    const r0 = d.getBoundingClientRect();
    let vis0 = d.open ? r0.height : sum.getBoundingClientRect().height;
    if (busy) {   // Tippen mitten im Gleiten: ab der gerade sichtbaren Höhe umkehren
      const m = /inset\(\s*0px\s+0px\s+([\d.]+)px/.exec(getComputedStyle(d).clipPath || "");
      if (m) vis0 = r0.height - parseFloat(m[1]);
      d._glide.forEach(a => a.cancel()); d._glide = null;
    }
    d._closing = false; d.classList.remove("closing");
    let fullH, endH, top1;
    if (opening) { d.open = true; fullH = endH = d.getBoundingClientRect().height; top1 = fol.map(f => f.getBoundingClientRect().top); }
    else { d.open = false; endH = d.getBoundingClientRect().height; top1 = fol.map(f => f.getBoundingClientRect().top); d.open = true; fullH = d.getBoundingClientRect().height; d._closing = true; d.classList.add("closing"); }   // Pfeil dreht schon beim Zuklappen
    const topNow = fol.map(f => f.getBoundingClientRect().top);
    const opt = { duration: opening ? 340 : 280, easing: EASE };
    const clip = hh => "inset(0px 0px " + Math.max(0, fullH - hh) + "px 0px)";
    const anims = [d.animate([{ clipPath: clip(vis0) }, { clipPath: clip(endH) }], opt)];
    fol.forEach((f, i) => {
      const from = top0[i] - topNow[i], to = top1[i] - topNow[i];
      if (Math.abs(from) > 0.5 || Math.abs(to) > 0.5) anims.push(f.animate([{ transform: "translateY(" + from + "px)" }, { transform: "translateY(" + to + "px)" }], opt));
    });
    [...d.children].filter(c => c !== sum).forEach(c => anims.push(c.animate(opening
      ? [{ opacity: 0, transform: "translateY(-6px)" }, { opacity: 1, transform: "none" }]
      : [{ opacity: 1 }, { opacity: 0 }], opt)));
    d._glide = anims;
    anims[0].onfinish = () => {
      if (d._glide !== anims) return;
      d._glide = null;
      if (d._closing) { d._closing = false; d.classList.remove("closing"); d.open = false; }   // im selben Bild: die Nachbarn stehen schon an ihrem neuen Platz
      anims.forEach(a => a.cancel());
    };
  });
}
function initTileLayout() {
  // Klappt man "Weitere Optionen" in einer Kachel auf oder zu, ändert sich ihre Höhe: Kacheln neu anordnen
  document.addEventListener("toggle", e => { if (e.target && e.target.matches && e.target.matches("details") && e.target.closest("li.note")) layoutTiles(); }, true);
  let ltFrame = 0;
  window.addEventListener("resize", () => { cancelAnimationFrame(ltFrame); ltFrame = requestAnimationFrame(() => { refitPinnedNote(); if (glided) { resizedWhileGliding = true; return; } if (!document.querySelector("ul li.note.open")) layoutTiles(); }); });   // offene Notiz: Liste liegt verdeckt darunter, Messen wartet (Tastatur ändert das Fenster Schritt für Schritt)   // höchstens einmal pro Bild, auch wenn die Tastatur das Fenster Schritt für Schritt ändert
  window.addEventListener("orientationchange", () => setTimeout(layoutTiles, 300));
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(layoutTiles);
}
// ---- Diagnose: läuft immer mit, bleibt nur im Speicher, enthält nie Notizinhalt (nur Zeiten, Größen und Elementnamen) ----
const DIAG = [];
function diag(kind, info) { DIAG.push(Math.round(performance.now()) + " " + kind + (info ? " " + info : "")); if (DIAG.length > 600) DIAG.shift(); }
function diagText() {
  const vv = window.visualViewport;
  return ["Chiffre " + ABOUT.version, navigator.userAgent, "Fenster " + innerWidth + "x" + innerHeight + " dpr " + devicePixelRatio + (vv ? " visual " + Math.round(vv.height) : ""), "Bewegung reduziert: " + reducedMotion(), "Lange Bilder messbar: " + (typeof PerformanceObserver !== "undefined" && (PerformanceObserver.supportedEntryTypes || []).includes("long-animation-frame")), "Notizen: " + notes.length, "KDF: " + (() => { const v = loadVault(); return v ? (v.v === 2 ? "argon2id " + v.m + "/" + v.t + "/" + v.p : "pbkdf2 " + v.iter) : "-"; })() + " wasm " + argonState + (kdfMs ? " letzte Ableitung " + kdfMs + " ms" + (kdfVia ? " (" + kdfVia + ")" : "") : ""), "---"].concat(DIAG).join("\n");
}
function initDiag() {
  const nm = n => !n ? "?" : n.nodeType !== 1 ? "text" : n.tagName.toLowerCase() + (typeof n.className === "string" && n.className ? "." + n.className.split(" ").slice(0, 2).join(".") : "");
  const vh = () => innerHeight + "/" + (window.visualViewport ? Math.round(window.visualViewport.height) : "-") + (document.body.classList.contains("kb") ? " kb" : "");
  diag("start", vh());
  window.addEventListener("resize", () => diag("resize", vh()));
  document.addEventListener("focusin", e => diag("focusin", nm(e.target)), true);
  document.addEventListener("focusout", e => diag("focusout", nm(e.target)), true);
  window.addEventListener("scroll", (() => { let t = 0; return () => { const n = performance.now(); if (n - t > 60) { t = n; diag("scroll", String(Math.round(scrollY))); } }; })(), { passive: true });
  try { new PerformanceObserver(l => l.getEntries().forEach(e => diag("layout-shift", e.value.toFixed(4) + " " + (e.sources || []).map(x => nm(x.node) + " " + Math.round(x.previousRect.y) + ">" + Math.round(x.currentRect.y) + " h" + Math.round(x.previousRect.height) + ">" + Math.round(x.currentRect.height)).join(" | ")))).observe({ type: "layout-shift", buffered: true }); } catch (e) {}
  try { new PerformanceObserver(l => l.getEntries().forEach(e => diag("longtask", Math.round(e.duration) + "ms ab " + Math.round(e.startTime)))).observe({ entryTypes: ["longtask"] }); } catch (e) {}
  // Lange Bilder (seit 1.45.91): wo die Zeit in einem Bild über 50 ms hängt. "aufgaben": Ereignisse und Skripte vor dem
  // Zeichnen, davon "erzwungen": Layout, das ein Skript durch Messen erzwang. "vorbereitung": requestAnimationFrame und Co.
  // "stil+layout+zeichnen": die Arbeit am Bild auf dem Hauptthread. Gibt es zu einer Bildlücke kein langes Bild, lag die
  // Zeit außerhalb des Hauptthreads (Rastern, Grafikchip). Nur Zeiten und Funktionsnamen aus app.js, keine Inhalte, keine Adressen.
  try {
    new PerformanceObserver(l => l.getEntries().forEach(e => {
      const end = e.startTime + e.duration, rs = e.renderStart || 0, sl = e.styleAndLayoutStart || 0, sc = e.scripts || [];
      const skript = sc.reduce((s, x) => s + (x.duration || 0), 0), erzw = sc.reduce((s, x) => s + (x.forcedStyleAndLayoutDuration || 0), 0);
      const top = sc.slice().sort((a, b) => (b.duration || 0) - (a.duration || 0))[0];
      const fn = top ? String(top.sourceFunctionName || top.invokerType || "").replace(/[^A-Za-z0-9_$.-]/g, "").slice(0, 40) : "";
      diag("langes-bild", Math.round(e.duration) + "ms ab " + Math.round(e.startTime)
        + " aufgaben " + Math.round((rs || end) - e.startTime) + " (skript " + Math.round(skript) + ", erzwungen " + Math.round(erzw) + ")"
        + " vorbereitung " + (rs ? Math.round((sl || end) - rs) : 0)
        + " stil+layout+zeichnen " + (sl ? Math.round(end - sl) : 0)
        + (fn ? " oben " + fn + " " + Math.round(top.duration || 0) + "ms" : ""));
    })).observe({ type: "long-animation-frame" });
  } catch (e) {}
  const oa = Element.prototype.animate;
  Element.prototype.animate = function (k, o) {
    const a = oa.call(this, k, o);
    diag("animate", nm(this) + " " + (o && o.duration));
    try { a.finished.then(() => diag("animate-ende", nm(this)), () => diag("animate-abbruch", nm(this))); } catch (e) {}
    return a;
  };
  let watching = 0;
  const watch = ms => {   // Bildabstände über 40 ms nach einer Berührung oder einem Seitenwechsel
    if (watching) return; watching = 1;
    let last = performance.now(); const end = last + ms;
    const f = () => { const t = performance.now(); if (t - last > 40) diag("bildluecke", Math.round(t - last) + "ms"); last = t; if (t < end) requestAnimationFrame(f); else watching = 0; };
    requestAnimationFrame(f);
  };
  // Ruhe vor einer Berührung (seit 1.45.91): hakt es nur nach einer Pause, bremst vermutlich das Handy in Ruhe herunter.
  // Jede Berührung beobachtet die folgenden Bilder, so fallen auch Lücken während des Wischens auf.
  let lastIn = performance.now();
  const onIn = () => { const n = performance.now(); if (n - lastIn > 3000) diag("ruhe", ((n - lastIn) / 1000).toFixed(1) + "s"); lastIn = n; watch(1500); };
  document.addEventListener("pointerdown", onIn, { capture: true, passive: true });
  document.addEventListener("keydown", onIn, true);
  // Bilder, die gerade entschlüsselt werden (seit 1.45.91): nur echte Arbeit, nicht der schnelle Weg über den Zwischenspeicher. Ohne Kennung.
  { const o = window.getImgUrl;
    if (typeof o === "function") window.getImgUrl = function (id, kind) {
      if (imgUrlCache.has(id + ":" + kind)) return o.apply(this, arguments);
      const t0 = performance.now(), p = o.apply(this, arguments);
      Promise.resolve(p).then(() => diag("bild", String(kind).slice(0, 4) + " " + Math.round(performance.now() - t0) + "ms"), () => {});
      return p;
    }; }
  const wrap = (name, tag) => { const o = window[name]; if (typeof o !== "function") return; window[name] = function () { diag(tag, [].map.call(arguments, a => typeof a === "string" && a.length < 12 ? a : "").join(" ")); watch(1500); const t0 = performance.now(); const r = o.apply(this, arguments); diag(tag + "-fertig", Math.round(performance.now() - t0) + "ms"); return r; }; };
  wrap("render", "render"); wrap("showPage", "showPage"); wrap("focusEditor", "focusEditor");
  // Untere Leiste nach einem Seitenwechsel Bild für Bild: Lage und Deckkraft, nur Änderungen
  { const o = window.showPage; let tw = 0;
    window.showPage = function () {
      const r = o.apply(this, arguments);
      const bar = document.querySelector(".tabs"); if (!bar || tw) return r;
      const end = performance.now() + 1800; let last = "";
      tw = 1; (function f() {
        const b = bar.getBoundingClientRect(), op = getComputedStyle(bar).opacity;
        const k = Math.round(b.top) + " h" + innerHeight + " o" + (+op).toFixed(2) + (document.body.classList.contains("kb") ? " kb" : "");
        if (k !== last) { last = k; diag("leiste", k); }
        if (performance.now() < end) requestAnimationFrame(f); else tw = 0;
      })();
      return r;
    }; }
  document.addEventListener("click", e => { const m = e.target.closest && e.target.closest(".note-main, .note-head button, .tab"); if (m) { diag("tipp", nm(m)); watch(1500); } }, true);
  // Verstecktes Kopieren: 5 Tipps auf die Versionsnummer in "Über Chiffre"
  const ver = $("aboutVer"); let taps = 0, tt = 0;
  if (ver) ver.addEventListener("click", () => {
    taps = performance.now() - tt < 2500 ? taps + 1 : 1; tt = performance.now();
    if (taps >= 5 && !$("diagCopy")) {
      const b = h("button", { class: "btn small", type: "button", id: "diagCopy", style: "margin-top:8px" }, "Diagnose kopieren");
      b.addEventListener("click", () => copyPlain(diagText()));
      ver.after(b);
    }
  });
}
/* Untere Leiste als Android-Element (seit 1.46.2). Die Oberfläche ist eine Webseite, und was an ihrer Unterkante klebt, kann der
   Tastatur nur verzögert folgen. Deshalb zeichnet die Hülle die untere Leiste im Editor und auf der Schreiben-Seite selbst und
   verschiebt sie im selben Bild wie die Tastatur. Die Leiste der Seite bleibt bestehen und bleibt maßgeblich: Aus ihr entsteht die
   Beschreibung (Lage, Größe und Farben jedes Knopfs, Symbol, Beschriftung), und ein Tipp auf die Android-Leiste löst genau ihren
   Knopf aus. Sobald die Android-Leiste steht, wird die der Seite unsichtbar (sie behält ihren Platz). Liegt irgendetwas über der
   Leiste (Menü, Auswahlfenster, Sperre), gleitet die Seite, wird gewischt oder öffnet sich eine Notiz noch, übernimmt sofort wieder
   die Leiste der Seite. */
const NBAR = { on: false, el: null, btns: [], sig: "", seq: 0, onSeq: 0, raf: 0, t: 0, last: 0 };
const IC_KEY = new Map(Object.entries(IC).map(([k, v]) => [v, k]));
let nbarCtx = null;
const nbarCols = new Map();
function nbarArgb(css) {
  const hit = nbarCols.get(css); if (hit) return hit;
  let out = "#00000000";
  try {
    if (!nbarCtx) { const c = document.createElement("canvas"); c.width = c.height = 1; nbarCtx = c.getContext("2d", { willReadFrequently: true }); }
    nbarCtx.clearRect(0, 0, 1, 1); nbarCtx.fillStyle = "rgba(0,0,0,0)"; nbarCtx.fillStyle = css; nbarCtx.fillRect(0, 0, 1, 1);
    const d = nbarCtx.getImageData(0, 0, 1, 1).data;
    out = "#" + [d[3], d[0], d[1], d[2]].map(v => v.toString(16).padStart(2, "0")).join("");
  } catch (e) {}
  if (nbarCols.size > 300) nbarCols.clear();
  nbarCols.set(css, out);
  return out;
}
const nbarR = v => Math.round(v * 10) / 10;
let nbarWhyLast = "";
function nbarWhy(w) { NBAR.why = w; return null; }   // Diagnose: warum gerade keine Android-Leiste (nur ein Stichwort)
function nbarSpec() {
  if (!window.ChiffreNative || typeof ChiffreNative.setNoteBar !== "function" || !key || $("appView").hidden) return nbarWhy("keine-huelle");
  if (backDrag || backOut || document.body.classList.contains("gliding")) return nbarWhy("wischen-gleiten");
  // Fenster, die über der Leiste liegen oder gleich liegen werden (auch während sie noch hereingleiten)
  if (!$("menuSheet").hidden || actEl || document.querySelector(".act") || colorDlg || iv.open || dr.open || selecting()) return nbarWhy("fenster");
  const sheet = openSheet();
  const bar = sheet ? sheet.querySelector(":scope > .note-bar") : (!$("pageWrite").hidden ? $("wBar") : null);
  if (!bar || !bar.isConnected) return nbarWhy("keine-leiste");
  if (sheet && (sheet.style.transform || sheet.style.visibility === "hidden" || (sheet.getAnimations && sheet.getAnimations().length))) return nbarWhy("notiz-bewegt");
  if (document.querySelector("body > li.note[aria-hidden=true]")) return nbarWhy("abbild");   // ein Abbild gleitet gerade hinaus
  const br = bar.getBoundingClientRect(), cs = getComputedStyle(bar);
  if (cs.display === "none" || cs.visibility === "hidden" || br.height < 20 || br.height > 200) return nbarWhy("leiste-unsichtbar");
  if (Math.abs(br.bottom - window.innerHeight) > 2 || br.left > 1 || br.right < window.innerWidth - 1) return nbarWhy("nicht-unten");   // nicht unten am Rand (z. B. quer)
  for (const x of [br.left + 6, br.left + br.width / 2, br.right - 6]) {   // nichts liegt über der Leiste
    const e = document.elementFromPoint(x, br.top + br.height / 2);
    if (!e || !(e === bar || bar.contains(e))) return nbarWhy("verdeckt");
  }
  const btns = [...bar.querySelectorAll("button")].filter(b => b.getClientRects().length);
  const b = [];
  for (const el of btns) {
    const svgs = el.querySelectorAll("svg"), p = svgs.length === 1 ? svgs[0].querySelector("path") : null, k = p && IC_KEY.get(p.getAttribute("d"));
    if (!k || el.textContent.trim()) return nbarWhy("unbekannter-knopf");   // etwas, das die Android-Leiste nicht zeichnen kann: die Seite behält ihre
    const r = el.getBoundingClientRect(), sr = svgs[0].getBoundingClientRect(), bs = getComputedStyle(el), ss = getComputedStyle(svgs[0]);
    b.push({ i: b.length, k, x: nbarR(r.left - br.left), y: nbarR(r.top - br.top), w: nbarR(r.width), h: nbarR(r.height),
      r: nbarR(Math.min(parseFloat(bs.borderTopLeftRadius) || 0, r.height / 2)), bg: nbarArgb(bs.backgroundColor),
      fg: nbarArgb(ss.fill && ss.fill !== "none" && !/url\(/.test(ss.fill) ? ss.fill : bs.color),
      ba: +(+bs.opacity).toFixed(3), ia: +(+ss.opacity).toFixed(3), s: nbarR(sr.width), l: el.getAttribute("aria-label") || "", e: !el.disabled });
  }
  if (!b.length) return nbarWhy("keine-knoepfe");
  // Farbe der Seite hinter der Leiste: Geht die Tastatur auf, wird die Seite sofort kleiner, die Tastatur gleitet aber noch.
  // Den Streifen dazwischen füllt die Hülle in dieser Farbe, damit dort keine Kante zu sehen ist.
  let pg = "";
  for (let el = bar.parentElement; el && !pg; el = el.parentElement) { const c = getComputedStyle(el).backgroundColor; if (c && nbarArgb(c).slice(1, 3) === "ff") pg = c; }
  if (!pg) pg = getComputedStyle(document.body).backgroundColor;
  return { bar, btns, spec: { on: true, h: nbarR(br.height), bg: nbarArgb(cs.backgroundColor), pg: nbarArgb(pg), b } };
}
function nbarPageBar(el, hide) {
  if (!el) return;
  el.classList.toggle("nbar-on", hide);
  if (hide) el.setAttribute("aria-hidden", "true"); else el.removeAttribute("aria-hidden");
}
function nbarOff() {
  if (!NBAR.on) return;
  NBAR.on = false; NBAR.sig = "";
  nbarPageBar(NBAR.el, false);   // zuerst die eigene Leiste zurück, dann die Android-Leiste weg: nie ein Bild ohne Leiste
  NBAR.el = null; NBAR.btns = [];
  nbarLiftCss();
  try { ChiffreNative.setNoteBar(JSON.stringify({ on: false, seq: ++NBAR.seq })); } catch (e) {}
}
function nbarSync() {
  NBAR.last = performance.now();
  NBAR.why = "";
  const got = nbarSpec();
  const why = got ? "an" : NBAR.why;
  if (why !== nbarWhyLast) { nbarWhyLast = why; try { diag("leiste-android", why); } catch (e) {} }
  // Lage-Gründe können einen Augenblick lang auftreten, während die Seite nach der Tastatur ihre neue Höhe bekommt: dann erst
  // nach kurzer Bestätigung umschalten, sonst flackert die Leiste einmal. Fenster, Wischen und Ähnliches gelten sofort.
  if (!got && NBAR.on && /^(nicht-unten|verdeckt|leiste-unsichtbar)$/.test(why)) {
    const now = performance.now();
    if (!NBAR.soft) NBAR.soft = now;
    if (now - NBAR.soft < 250) { clearTimeout(NBAR.softT); NBAR.softT = setTimeout(() => nbarSoon(true), 130); return; }
  }
  NBAR.soft = 0;
  if (!got) { nbarOff(); return; }
  const sig = JSON.stringify(got.spec);
  if (NBAR.on && sig === NBAR.sig && NBAR.el === got.bar) { NBAR.btns = got.btns; return; }
  const seq = ++NBAR.seq;
  let ok = false;
  try { ok = ChiffreNative.setNoteBar(JSON.stringify(Object.assign({ seq }, got.spec))) === true; } catch (e) { ok = false; }
  if (!ok) { try { diag("leiste-android", "abgelehnt"); } catch (e) {} nbarOff(); return; }
  if (NBAR.el && NBAR.el !== got.bar) nbarPageBar(NBAR.el, false);
  if (!NBAR.on || NBAR.el !== got.bar) NBAR.onSeq = seq;
  NBAR.on = true; NBAR.el = got.bar; NBAR.btns = got.btns; NBAR.sig = sig;
  nbarLiftCss();
}
// Die Hülle meldet: die Android-Leiste steht. Erst jetzt wird die der Seite unsichtbar.
window.chiffreNbarShown = seq => { if (NBAR.on && NBAR.el && +seq >= (NBAR.onSeq || 0)) { if (!NBAR.el.classList.contains("nbar-on")) { try { diag("leiste-android", "steht"); } catch (e) {} } nbarPageBar(NBAR.el, true); } };
// Vorgriff der Android-Leiste (Pixel): steht sie höher, weil die Tastatur gleich noch wächst, rücken die Hinweise über ihr
// (Zeitvorschlag, Checklisten-Knöpfe) um dasselbe Stück mit hoch, damit die Leiste sie nicht verdeckt
function nbarLiftCss() { try { document.documentElement.style.setProperty("--nbar-lift", (NBAR.on ? NBAR.lift || 0 : 0) + "px"); } catch (e) {} }
window.chiffreNbarLift = px => { NBAR.lift = Math.max(0, Math.min(200, Math.round(+px || 0))); nbarLiftCss(); };
// Tipp auf die Android-Leiste: derselbe Knopf der Seite
window.chiffreNbarTap = i => { const b = NBAR.btns[+i]; if (NBAR.on && b && b.isConnected && !b.disabled) b.click(); };
function nbarSoon(now) {
  if (now) { clearTimeout(NBAR.t); NBAR.t = 0; if (!NBAR.raf) NBAR.raf = requestAnimationFrame(() => { NBAR.raf = 0; try { nbarSync(); } catch (e) { nbarOff(); } }); return; }
  if (NBAR.t || NBAR.raf) return;
  NBAR.t = setTimeout(() => { NBAR.t = 0; nbarSoon(true); }, Math.max(0, 150 - (performance.now() - NBAR.last)));   // beim Schreiben höchstens etwa sechsmal pro Sekunde
}
function nbarInit() {
  if (!window.ChiffreNative || typeof ChiffreNative.setNoteBar !== "function" || !window.MutationObserver) return;
  // Beim Start immer einmal "aus": stand von einem früheren Laden der Seite noch eine Android-Leiste, bleibt sie nicht stehen
  try { ChiffreNative.setNoteBar(JSON.stringify({ on: false, seq: ++NBAR.seq })); } catch (e) {}
  // Änderungen im Textbereich (Schreiben) nur gedrosselt prüfen; alles andere (Menü, Fenster, Leiste selbst) im nächsten Bild
  new MutationObserver(list => {
    let urgent = false;
    for (const m of list) {
      const t = m.target.nodeType === 1 ? m.target : m.target.parentElement;
      if (!t || !t.closest || !t.closest(".note.open .note-body, #pageWrite .title-wrap, #pageWrite textarea, #pageWrite .w-meta")) { urgent = true; break; }
    }
    nbarSoon(urgent);
  }).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "style", "hidden", "disabled", "open", "aria-pressed", "data-c"] });
  window.addEventListener("resize", () => nbarSoon(true));
  document.addEventListener("focusin", () => nbarSoon(true), true);
  document.addEventListener("scroll", () => { if (NBAR.on) nbarSoon(true); }, { capture: true, passive: true });   // quer steht die Leiste im Fluss und kann mitscrollen
  setInterval(() => nbarSoon(false), 300);   // Ende von Bewegungen (Öffnen einer Notiz) meldet keine Änderung im Dokument
}
function initKeyboardWatch() {
  // Tastatur offen = Fensterhöhe deutlich kleiner als zuvor: untere Leiste ausblenden
  // Fensterhöhe ohne Ausreißer: manche WebViews melden während einer Animation kurz eine viel zu große Höhe (im Protokoll 1560 statt 828)
  const vh = () => {
    const v = window.visualViewport;
    return Math.min(window.innerHeight, v ? v.height * v.scale : window.innerHeight);
  };
  let max = vh();
  kbFullH = max;
  document.addEventListener("pointerdown", () => { if (glidePin && glidePin.hold) releasePin(true); }, true);
  const coarse = () => { try { return window.matchMedia("(pointer: coarse)").matches; } catch (e) { return false; } };
  const typing = () => {
    const a = document.activeElement;
    return !!a && (a.tagName === "TEXTAREA" || a.isContentEditable || (a.tagName === "INPUT" && !/^(checkbox|radio|button|submit|range|file|color)$/.test(a.type)));
  };
  // final: letzte Prüfung nach dem Zugehen. Hat auf dem Handy kein Textfeld mehr den Fokus, kann keine Tastatur offen sein.
  let lastResize = 0, lastBlur = 0, calmT = 0;
  const check = final => {
    if (vh() > max) max = vh();
    kbFullH = max;
    if (glided) return;
    const now = performance.now();   // mitten im Seitenwechsel bleibt alles stehen; danach prüft settlePages
    let kb = vh() < max - 150;
    // Nur eingreifen, wenn sich das Fenster seit einer Weile nicht mehr bewegt: sonst geht die Tastatur gerade noch zu,
    // die Leiste würde zu früh über ihr erscheinen und beim Ende der Bewegung ein zweites Mal springen.
    if (kb && final === true && coarse() && !typing() && performance.now() - Math.max(lastResize, lastBlur) > 900) kb = false;
    // Die Leiste erscheint erst, wenn das Fenster zur Ruhe gekommen ist: geht die Tastatur zu, wächst das Fenster in Schritten,
    // und eine Leiste, die schon gleitet, würde bei jedem Schritt ein Stück springen.
    if (!kb && document.body.classList.contains("kb") && now - lastResize < 160) {
      kb = true;
      clearTimeout(calmT); calmT = setTimeout(() => check(), 180);
    }
    if (kb !== document.body.classList.contains("kb")) { try { diag(kb ? "kb-an" : "kb-aus", Math.round(vh()) + "/" + Math.round(max)); } catch (e) {} }
    document.body.classList.toggle("kb", kb);
  };
  // Die Tastatur braucht beim Zugehen etwas Zeit und meldet das Ende nicht immer: ein paar Mal nachprüfen, damit die Leiste nie hängen bleibt
  let soonT = [];
  const soon = () => { soonT.forEach(clearTimeout); soonT = [1000, 1800].map(t => setTimeout(() => check(true), t)); };
  kbCheckFn = () => { check(); soon(); };
  window.addEventListener("resize", () => { lastResize = performance.now(); check(); });
  setInterval(() => { if (document.body.classList.contains("kb")) check(true); }, 1000);   // hängt die Leiste trotzdem, löst sich das hier spätestens nach einer Sekunde
  document.addEventListener("focusout", () => { lastBlur = performance.now(); soon(); }, true);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { check(); soon(); } });
  window.addEventListener("orientationchange", () => { setTimeout(() => { max = vh(); kbFullH = max; check(); }, 300); });
}

function initKeepFocus() {
  // Tippen auf einen Knopf im Bearbeiten-Bereich darf das Textfeld nicht verlassen: sonst klappt die Tastatur zu,
  // das Layout verschiebt sich unter dem Finger und der erste Tipp auf "Speichern" geht ins Leere.
  const keep = e => {
    const b = e.target.closest && e.target.closest(".note-body button, .note-head button, .note-bar button");
    const a = document.activeElement;
    if (b && a && (a.tagName === "TEXTAREA" || (a.tagName === "INPUT" && a.type !== "checkbox"))) e.preventDefault();
  };
  $("pageNotes").addEventListener("pointerdown", keep);
  $("pageNotes").addEventListener("mousedown", keep);
}
/* Liegt der Finger in einer Leiste, die sich seitlich schieben lässt (etwa die Etiketten oben), gehört das Wischen ihr,
   nicht dem Seitenwechsel. Sonst rutscht man beim Durchblättern der Etiketten in den Editor. */
function sideScroller(el, stop) {
  for (; el && el !== stop && el.nodeType === 1; el = el.parentElement) {
    if (el.scrollWidth > el.clientWidth + 2) { const ox = getComputedStyle(el).overflowX; if (ox === "auto" || ox === "scroll") return true; }
  }
  return false;
}
/* Das Textfeld ist nur so hoch wie sein Text (wie bei nativen Notizapps). Die leere Fläche darunter gehört nicht zum Feld:
   Antippen setzt den Cursor ans Textende und öffnet die Tastatur, langes Halten markiert nichts. */
function bindFieldFill(wrap, ta) {
  wrap.addEventListener("click", e => {
    if (e.target === ta || ta.disabled || ta.readOnly) return;
    e.preventDefault();
    const n = ta.value.length;
    try { ta.focus(); ta.setSelectionRange(n, n); } catch (er) {}
    try { const nat = window.ChiffreNative; if (nat && typeof nat.showKeyboard === "function") nat.showKeyboard(); } catch (er) {}
  });
  wrap.addEventListener("contextmenu", e => { if (e.target !== ta) e.preventDefault(); });
}
function initSwipe() {
  let x0 = 0, y0 = 0, ok = false, inField = false, t0 = 0, selAt = false;
  const area = $("appView");
  const FIELD = "textarea, input[type=text], input[type=password], input:not([type])";
  area.addEventListener("touchstart", e => {
    const t = e.touches[0], tg = e.target.closest ? e.target : null;
    // die leere Fläche unter dem Text gehört für das Wischen zum Schreibfeld (dieselben Regeln)
    inField = !!(tg && (tg.closest(FIELD) || tg.closest('label.field[for="composer"], .ta-wrap')));
    // Rand des Bildschirms gehört der Zurück-Geste; Auswahllisten und Datumsfelder bleiben unberührt
    ok = e.touches.length === 1 && t.clientX > 28 && t.clientX < window.innerWidth - 28 &&
         !(tg && tg.closest("select, input[type=date], input[type=datetime-local], input[type=file], input[type=range], #focusBar")) &&
         !sideScroller(tg, area);
    x0 = t.clientX; y0 = t.clientY; t0 = Date.now(); lx = 0; ly = 0;
    selAt = false;   // war beim Aufsetzen Text markiert? Dann gehört die Bewegung dem Markieren, auch wenn die Markierung später weg ist
    // markierter Text im Feld, das gerade den Fokus hat, egal wo der Finger aufsetzt
    try { const a = document.activeElement; selAt = !!(a && a.closest && a.closest(FIELD) && typeof a.selectionStart === "number" && a.selectionStart !== a.selectionEnd); } catch (er) {}
  }, { passive: true });
  // Wisch auswerten. final: Finger ist oben (touchend) oder die WebView hat die Berührung übernommen (touchcancel).
  const judge = (x, y, final) => {
    if (!ok) return;
    const dx = x - x0, dy = y - y0;
    if (Math.abs(dx) < 70 || Math.abs(dx) < 1.6 * Math.abs(dy)) { if (final) ok = false; return; }
    if (inField) {
      // In Textfeldern zählt nur ein schneller, deutlicher Wisch ohne markierten Text. Langsames Ziehen bleibt dem Markieren vorbehalten.
      const a = document.activeElement;
      const selected = a && typeof a.selectionStart === "number" && a.selectionStart !== a.selectionEnd;
      if (Date.now() - t0 > 350 || selected || selAt) { ok = false; return; }
      if (Math.abs(dx) < 90) { if (final) ok = false; return; }
    }
    ok = false;
    showPage(dx < 0 ? "notes" : "write");
  };
  let lx = 0, ly = 0;
  area.addEventListener("touchmove", e => {
    if (!ok) return;
    if (e.touches.length !== 1) { ok = false; return; }
    const t = e.touches[0]; lx = t.clientX; ly = t.clientY;
    if (!inField) return;
    // Im Textfeld: ein schneller, waagerechter Wisch gehört dem Seitenwechsel. Die WebView soll daraus kein
    // Cursor-Ziehen machen (sonst erscheint ihre Lupe an der Cursorzeile). Langsames Ziehen und Scrollen bleiben unberührt.
    const dx = lx - x0, dy = ly - y0;
    if (selAt) { ok = false; return; }   // markierter Text: kein Seitenwechsel, Markierung und Griffe bleiben
    if (Date.now() - t0 <= 350 && Math.abs(dx) > 10 && Math.abs(dx) > 1.6 * Math.abs(dy)) {
      if (e.cancelable) e.preventDefault();
      // hat die WebView schon mit dem Cursor-Ziehen begonnen, beendet erst der Fokusverlust ihre Lupe
      try { const a = document.activeElement; if (a && a.blur && a.closest && a.closest(FIELD)) a.blur(); } catch (er) {}
    }
    // schon während der Bewegung entscheiden: zieht die WebView die Berührung doch an sich, meldet sie kein touchend
    judge(lx, ly, false);
  }, { passive: false });
  area.addEventListener("touchend", e => { const t = e.changedTouches[0]; if (t) judge(t.clientX, t.clientY, true); else ok = false; }, { passive: true });
  area.addEventListener("touchcancel", () => { if (ok && (lx || ly)) judge(lx, ly, true); ok = false; }, { passive: true });
  $("tabWrite").addEventListener("click", () => showPage("write"));
  $("tabNotes").addEventListener("click", () => showPage("notes"));
  if (document.body.classList.contains("tidy")) tidyNav();
}
/* Untere Leiste, seit Schreiben eine Vollseite ist (1.45.93): Sie war nur noch über der Notizliste zu sehen, dort war "Notizen"
   immer schon ausgewählt und tat nichts (auch sein Punkt "da wartet etwas" nicht; den zeigt jetzt "Notizen" oben links beim
   Schreiben). Deshalb steht dort nur noch "Schreiben", als einfacher Knopf statt als Reiter: jede Seite hat genau einen Knopf
   zur anderen. "Notizen" bleibt versteckt im Dokument (die alte Schreiben-Seite der Prüfungen braucht es noch). */
function tidyNav() {
  const bar = document.querySelector(".tabs"), w = $("tabWrite"), n = $("tabNotes");
  if (bar) { bar.removeAttribute("role"); bar.removeAttribute("aria-label"); }
  ["role", "aria-selected", "aria-controls"].forEach(a => w.removeAttribute(a));
  n.hidden = true;
  ["pageWrite", "pageNotes"].forEach(id => { const pg = $(id); if (pg) { pg.removeAttribute("role"); pg.removeAttribute("aria-labelledby"); } });
}

/* Einstellungen */
/* Bilder: verkleinert, einzeln verschlüsselt, in IndexedDB. Die Notiz merkt sich nur die Kennungen (note.img). */
const IMG_FULL = 1280, IMG_PDF = 2000, IMG_THUMB = 320, IMG_MAX_PER_NOTE = 20, IMG_MAX_TOTAL = 80, IMG_MAX_SRC = 30 * 1024 * 1024, BACKUP_MAX_CHARS = 32 * 1024 * 1024;   // Sicherung: dieselbe Grenze wie in der App (MAX_SAVE_CHARS), 80 Bilder passen hinein
let imgDbP = null;
function imgAvailable() { return !!window.indexedDB; }
function imgDb() {
  if (!imgDbP) imgDbP = new Promise((res, rej) => {
    if (!window.indexedDB) { rej(new Error("no idb")); return; }
    const r = indexedDB.open("chiffre-img", 1);
    r.onupgradeneeded = () => { r.result.createObjectStore("img", { keyPath: "id" }); };
    r.onsuccess = () => res(r.result);
    r.onerror = () => { imgDbP = null; rej(r.error); };
  });
  return imgDbP;
}
function imgTx(mode, fn) {
  return imgDb().then(db => new Promise((res, rej) => {
    const tx = db.transaction("img", mode);
    const rq = fn(tx.objectStore("img"));
    tx.oncomplete = () => res(rq ? rq.result : undefined);
    tx.onerror = () => rej(tx.error); tx.onabort = () => rej(tx.error);
  }));
}
const imgPut = rec => imgTx("readwrite", s => s.put(rec));
const imgGet = id => imgTx("readonly", s => s.get(id));
const imgDel = id => imgTx("readwrite", s => s.delete(id));
const imgIds = () => imgTx("readonly", s => s.getAllKeys());
const imgClear = () => imgTx("readwrite", s => s.clear());
async function sealBytes(k, u8) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  return { iv, ct: await crypto.subtle.encrypt({ name: "AES-GCM", iv }, k, u8) };
}
async function unsealBytes(k, o) { return new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: o.iv }, k, o.ct)); }
/* Bilder sind an ihre Kennung und Art (t = Vorschau, f = groß) gebunden (AAD). Vertauschte Datensätze lassen sich
   dann nicht mehr entschlüsseln. Ältere Bilder ohne Bindung (a fehlt) bleiben lesbar und werden beim Öffnen umgestellt. */
const imgAad = (id, kind) => enc.encode("chiffre-img-v1|" + kind + "|" + id);
async function sealImg(k, id, kind, u8) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  return { iv, ct: await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: imgAad(id, kind) }, k, u8), a: 1 };
}
async function openImg(k, id, kind, o) {
  if (!o || typeof o !== "object" || !imgFmtOk(o)) throw new DOMException("unbekanntes Format", "OperationError");   // wie beschädigt, überall gleich
  if (o.a === 1) return new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: o.iv, additionalData: imgAad(id, kind) }, k, o.ct));
  return unsealBytes(k, o);
}
const u8of = x => x instanceof Uint8Array ? x : ArrayBuffer.isView(x) ? new Uint8Array(x.buffer, x.byteOffset, x.byteLength) : new Uint8Array(x);
const imgJson = o => Object.assign({ iv: b64(u8of(o.iv)), ct: b64(u8of(o.ct)) }, o.a === 1 ? { a: 1 } : {});
/* Strukturell vollständig (seit 1.45.85): Vorschau und großes Bild, jeweils IV (12 Byte), Chiffretext samt Prüfsumme
   (mindestens 16 Byte) und ein bekanntes Formatkennzeichen: a === 1 (an Kennung und Art gebunden) oder fehlt (älteres Format).
   Jeder andere Wert gilt als beschädigt, statt still als älteres Format behandelt zu werden. Gilt für Passwortwechsel, beide
   Sicherungsarten und das Wiederherstellen. Ob der Inhalt unversehrt ist, zeigt erst das Entschlüsseln (AES-GCM prüft die Prüfsumme). */
const imgFmtOk = o => o.a === undefined || o.a === 1;
function imgPartOk(o) {
  if (!o || typeof o !== "object") return false;
  const len = x => x instanceof ArrayBuffer || ArrayBuffer.isView(x) ? x.byteLength : -1;
  return len(o.iv) === 12 && len(o.ct) >= 16 && imgFmtOk(o);
}
const imgRecOk = rec => !!rec && typeof rec === "object" && imgPartOk(rec.t) && imgPartOk(rec.f);
const imgFromJson = o => Object.assign({ iv: ub64(o.iv), ct: ub64(o.ct) }, o.a === 1 ? { a: 1 } : {});
/* Maße aus dem Dateikopf, ohne das Bild zu dekodieren (JPEG, PNG, GIF, WebP, BMP, HEIC/AVIF); null, wenn sie sich nicht
   lesen lassen. So wird ein Bild mit sehr vielen Bildpunkten abgelehnt, bevor es Speicher belegt (seit 1.45.84). */
// Höchstens so viele Bildpunkte beim Anhängen. Chromium dekodiert ein Bild immer erst in voller Größe (auch mit
// resizeWidth) und verkleinert danach; diese Prüfung vor dem Dekodieren ist daher die eigentliche Speichergrenze (64 MP ≈ 256 MB)
const IMG_MAX_PIXELS = 64 * 1000 * 1000;
const IMG_TYPES = /^image\/(jpeg|pjpeg|jpg|png|apng|gif|bmp|x-ms-bmp|webp|heic|heif|avif)$/i;   // Formate, deren Maße imageDims liest
const IMG_DECODE_PIXELS = 24 * 1000 * 1000;   // bis hierher darf ein Bild ohne Verkleinern und auf älteren Wegen dekodiert werden
/* Breite fürs verkleinerte Dekodieren (0: ohne Verkleinern). Sie bestimmt die Größe des Ergebnisses, nicht den Spitzenverbrauch
   (siehe IMG_MAX_PIXELS). Die Maße aus dem Dateikopf kennen die Drehung (EXIF) nicht, der Browser wendet die Breite aber auf
   das gedrehte Bild an; ein gedrehter schmaler Streifen würde dabei zusätzlich vergrößert. Deshalb: kleine Bilder (bis
   IMG_DECODE_PIXELS) ohne Verkleinern, wenn es nichts bringt oder gedreht vergrößern würde. Sonst nie breiter als die
   kürzere Seite der Datei und in beiden Lesarten höchstens IMG_DECODE_PIXELS (Breite² × Seitenverhältnis); ein normales
   Foto kommt dabei genau auf die gewünschte lange Seite. */
function decodeWidth(w, h, want) {
  const ideal = w >= h ? Math.min(want, w) : Math.max(1, Math.round(Math.min(want, h) * w / h));
  if (w * h <= IMG_DECODE_PIXELS && (ideal >= w || ideal > h)) return 0;
  return Math.max(1, Math.min(ideal, w, h, Math.floor(Math.sqrt(IMG_DECODE_PIXELS / Math.max(w / h, h / w)))));
}
/* GIF: Ragt das erste Einzelbild über die Angabe im Kopf hinaus, vergrößert Chromium das ganze Bild darauf (Versatz +
   Größe). Deshalb alle Einzelbilder durchgehen und die größte Ausdehnung nehmen; die Datei ist höchstens IMG_MAX_SRC groß.
   Endet die Datei mitten drin, zählen die Einzelbilder bis dahin. Ohne Einzelbild oder bei fremden Blöcken davor: null. */
async function gifDims(file) {
  const b = new Uint8Array(await file.arrayBuffer());
  if (b.length < 13) return null;
  const u16 = i => b[i] | (b[i + 1] << 8);
  let w = u16(6), h = u16(8), frames = 0, p = 13;
  if (b[10] & 0x80) p += 3 * (1 << ((b[10] & 7) + 1));   // globale Farbtabelle
  const skip = () => { while (p < b.length) { const n = b[p++]; if (n === 0) return true; p += n; } return false; };   // Unterblöcke
  while (p < b.length) {
    const t = b[p++];
    if (t === 0x3b) break;   // Ende der Datei
    if (t === 0x21) { p++; if (!skip()) break; continue; }   // Erweiterung (Kommentar, Animation usw.)
    if (t !== 0x2c || p + 9 > b.length) { if (!frames) return null; break; }
    w = Math.max(w, u16(p) + u16(p + 4)); h = Math.max(h, u16(p + 2) + u16(p + 6)); frames++;
    const pk = b[p + 8]; p += 9;
    if (pk & 0x80) p += 3 * (1 << ((pk & 7) + 1));   // eigene Farbtabelle
    p++;   // Startgröße der Kompression
    if (!skip()) break;
  }
  return frames ? [w, h] : null;
}
/* HEIC, AVIF (ISO-BMFF): die Größe des Hauptbildes aus dem meta-Kasten (pitm → ipma → ispe). Alle Kästen der obersten
   Ebene werden über ihre Längen durchgegangen; meta muss genau einmal da sein und wird ganz gelesen (höchstens 1 MiB).
   Zurück: [Breite, Höhe, größte Fläche aller Größenangaben in der Datei] oder null, wenn etwas fehlt oder unklar ist. */
async function bmffDims(file) {
  const rd = async (pos, n) => new Uint8Array(await file.slice(pos, pos + n).arrayBuffer());
  const be = (a, i) => a[i] * 16777216 + ((a[i + 1] << 16) | (a[i + 2] << 8) | a[i + 3]);
  const tag = (a, i) => String.fromCharCode(a[i], a[i + 1], a[i + 2], a[i + 3]);
  const head = (a, p, to) => {   // Kastenkopf bei p: [Typ, Inhaltsanfang, Ende] oder null
    if (p + 8 > to) return null;
    let size = be(a, p), hl = 8;
    if (size === 1) { if (p + 16 > to) return null; size = be(a, p + 8) * 4294967296 + be(a, p + 12); hl = 16; }
    else if (size === 0) size = to - p;
    return size < hl || p + size > to ? null : [tag(a, p + 4), p + hl, p + size];
  };
  const boxes = (a, from, to) => { const out = []; for (let p = from; p < to;) { const x = head(a, p, to); if (!x) return null; out.push(x); p = x[2]; } return out; };
  const one = (list, t) => { const f = list.filter(x => x[0] === t); return f.length === 1 ? f[0] : null; };
  let pos = 0, meta = null;
  for (let n = 0; pos < file.size; n++) {
    if (n >= 1000) return null;
    const h = await rd(pos, 16); if (h.length < 8) return null;   // nur der Kopf; große Kästen (Bilddaten) werden übersprungen
    let size = be(h, 0), hl = 8;
    if (size === 1) { if (h.length < 16) return null; size = be(h, 8) * 4294967296 + be(h, 12); hl = 16; }
    else if (size === 0) size = file.size - pos;
    if (size < hl || pos + size > file.size) return null;
    if (tag(h, 4) === "meta") { if (meta || size - hl > 1048576) return null; meta = await rd(pos + hl, size - hl); }
    pos += size;
  }
  if (!meta || meta.length < 4) return null;
  const top = boxes(meta, 4, meta.length);   // meta ist ein FullBox: zuerst 4 Byte Version und Flags
  const pitm = top && one(top, "pitm"), iprp = top && one(top, "iprp");
  if (!pitm || !iprp || pitm[2] - pitm[1] < (meta[pitm[1]] === 0 ? 6 : 8)) return null;
  const primary = meta[pitm[1]] === 0 ? (meta[pitm[1] + 4] << 8) | meta[pitm[1] + 5] : be(meta, pitm[1] + 4);
  const pr = boxes(meta, iprp[1], iprp[2]), ipco = pr && one(pr, "ipco"), props = ipco && boxes(meta, ipco[1], ipco[2]);
  if (!props) return null;
  const ispe = q => q && q[0] === "ispe" && q[2] - q[1] >= 12 ? [be(meta, q[1] + 4), be(meta, q[1] + 8)] : null;
  let most = 0, dims = null;
  for (const q of props) { if (q[0] !== "ispe") continue; const d = ispe(q); if (!d) return null; most = Math.max(most, d[0] * d[1]); }
  for (const m of pr.filter(x => x[0] === "ipma")) {
    let p = m[1]; if (p + 8 > m[2]) return null;
    const ver = meta[p], wide = meta[p + 3] & 1, count = be(meta, p + 4); p += 8;
    for (let e = 0; e < count; e++) {
      const il = ver < 1 ? 2 : 4; if (p + il + 1 > m[2]) return null;
      const id = il === 2 ? (meta[p] << 8) | meta[p + 1] : be(meta, p); p += il;
      const na = meta[p++], al = wide ? 2 : 1; if (p + na * al > m[2]) return null;
      for (let k = 0; k < na; k++, p += al) {
        const idx = al === 2 ? ((meta[p] << 8) | meta[p + 1]) & 0x7fff : meta[p] & 0x7f;
        if (id !== primary || !idx) continue;
        const d = ispe(props[idx - 1]);
        if (d) { if (dims && (dims[0] !== d[0] || dims[1] !== d[1])) return null; dims = d; }
      }
    }
  }
  return dims && dims[0] > 0 && dims[1] > 0 ? [dims[0], dims[1], Math.max(most, dims[0] * dims[1])] : null;
}
async function imageDims(file) {
  const ftyp = new Uint8Array(await file.slice(0, 8).arrayBuffer());
  if (ftyp.length >= 8 && String.fromCharCode(...ftyp.subarray(4, 8)) === "ftyp") return bmffDims(file);
  if (ftyp.length >= 4 && String.fromCharCode(...ftyp.subarray(0, 4)) === "GIF8") return gifDims(file);
  const b = new Uint8Array(await file.slice(0, 65536).arrayBuffer());
  const u16le = i => b[i] | (b[i + 1] << 8);
  const u32be = i => b[i] * 16777216 + ((b[i + 1] << 16) | (b[i + 2] << 8) | b[i + 3]);
  const i32le = i => b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24);
  const txt = (i, n) => String.fromCharCode(...b.subarray(i, i + n));
  if (b.length >= 24 && u32be(0) === 0x89504e47 && txt(12, 4) === "IHDR") return [u32be(16), u32be(20)];
  if (b.length >= 26 && txt(0, 2) === "BM") return [Math.abs(i32le(18)), Math.abs(i32le(22))];
  if (b.length >= 30 && txt(0, 4) === "RIFF" && txt(8, 4) === "WEBP") {
    const c = txt(12, 4);
    if (c === "VP8X") return [1 + (b[24] | (b[25] << 8) | (b[26] << 16)), 1 + (b[27] | (b[28] << 8) | (b[29] << 16))];
    if (c === "VP8L" && b[20] === 0x2f) { const v = (b[21] | (b[22] << 8) | (b[23] << 16) | (b[24] << 24)) >>> 0; return [1 + (v & 0x3fff), 1 + ((v >>> 14) & 0x3fff)]; }
    if (c === "VP8 " && b[23] === 0x9d && b[24] === 0x01 && b[25] === 0x2a) return [u16le(26) & 0x3fff, u16le(28) & 0x3fff];
    return null;
  }
  if (b.length >= 4 && b[0] === 0xff && b[1] === 0xd8) {   // JPEG: von Segment zu Segment bis zur Bildgröße (SOF)
    let pos = 2;
    for (let n = 0; n < 2000; n++) {
      const m = new Uint8Array(await file.slice(pos, pos + 10).arrayBuffer());
      if (m.length < 4 || m[0] !== 0xff) return null;
      const mk = m[1];
      if (mk === 0xff) { pos++; continue; }
      if (mk === 0x01 || (mk >= 0xd0 && mk <= 0xd8)) { pos += 2; continue; }
      if (mk === 0xd9 || mk === 0xda) return null;   // Ende oder Bilddaten, ohne dass eine Größe kam
      const len = (m[2] << 8) | m[3];
      if (len < 2) return null;
      if (mk >= 0xc0 && mk <= 0xcf && mk !== 0xc4 && mk !== 0xc8 && mk !== 0xcc) return m.length >= 9 ? [(m[7] << 8) | m[8], (m[5] << 8) | m[6]] : null;
      pos += 2 + len;
    }
    return null;
  }
  return null;
}
async function decodeImage(file, maxSide) {
  if (maxSide) {
    // verkleinert dekodieren (nur die Breite, damit das Seitenverhältnis bleibt): genau ein Versuch, kein Rückfall auf
    // einen anderen Weg. Klappt es nicht, wird das Bild abgelehnt.
    if (typeof createImageBitmap !== "function") throw new Error("bad");
    return await createImageBitmap(file, { imageOrientation: "from-image", resizeWidth: maxSide, resizeQuality: "high" });
  }
  // ohne Verkleinern nur kleine Bilder (höchstens IMG_DECODE_PIXELS, siehe decodeWidth); hier sind auch ältere Wege erlaubt
  if (typeof createImageBitmap === "function") {
    try { return await createImageBitmap(file, { imageOrientation: "from-image" }); } catch (e) {}
    try { return await createImageBitmap(file); } catch (e) {}
  }
  const url = URL.createObjectURL(file);
  try { const im = new Image(); im.src = url; await im.decode(); return im; } finally { URL.revokeObjectURL(url); }
}
function scaleToJpeg(src, w0, h0, max, q) {
  const s = Math.min(1, max / Math.max(w0, h0));
  const w = Math.max(1, Math.round(w0 * s)), hh = Math.max(1, Math.round(h0 * s));
  const cv = document.createElement("canvas"); cv.width = w; cv.height = hh;
  const ctx = cv.getContext("2d"); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, hh); ctx.drawImage(src, 0, 0, w, hh);
  return new Promise((res, rej) => cv.toBlob(b => b ? b.arrayBuffer().then(ab => res(new Uint8Array(ab)), rej) : rej(new Error("jpeg")), "image/jpeg", q));
}
async function processImage(file, full) {
  if (file.size > IMG_MAX_SRC) throw new Error("big");
  let dims = null;
  try { dims = await imageDims(file); } catch (e) { dims = null; }
  // Maße nicht lesbar: lieber ablehnen als blind dekodieren. Ein Bild in einem anderen Format (etwa TIFF) heißt
  // "format", eine kaputte oder fremde Datei (auch mit Bildendung) "nicht lesbar"
  if (!dims) throw new Error(/^image\//.test(file.type || "") && !IMG_TYPES.test(file.type) ? "format" : "bad");
  if (!(dims[0] > 0 && dims[1] > 0)) throw new Error("dim");
  if ((dims[2] || dims[0] * dims[1]) > IMG_MAX_PIXELS) throw new Error("pixels");   // bei AVIF/HEIC: auch keine andere Größenangabe darüber
  // gleich verkleinert dekodieren; in voller Größe nur kleine Bilder (höchstens IMG_DECODE_PIXELS), in jeder Drehung
  const src = await decodeImage(file, decodeWidth(dims[0], dims[1], full || IMG_FULL));
  try {
    const w0 = src.width || src.naturalWidth, h0 = src.height || src.naturalHeight;
    if (!w0 || !h0) throw new Error("dim");
    const f = await scaleToJpeg(src, w0, h0, full || IMG_FULL, full === IMG_PDF ? 0.8 : 0.75);
    const t = await scaleToJpeg(src, w0, h0, IMG_THUMB, 0.7);
    return { f, t };
  } finally { if (src.close) { try { src.close(); } catch (e) {} } }   // auch bei Fehlern sofort freigeben
}
const imgUrlCache = new Map();   // nur im Arbeitsspeicher, beim Sperren verworfen
async function getImgUrl(id, kind, cache) {
  const ck = id + ":" + kind;
  if (imgUrlCache.has(ck)) return imgUrlCache.get(ck);
  if (!key) return null;
  const rec = await imgGet(id);
  if (!rec || !rec[kind]) return null;
  const useKey = key;
  const bytes = await openImg(useKey, id, kind, rec[kind]);
  if (!key) return null;
  if (rec[kind].a !== 1 && key === useKey && !imgBusy) {   // älteres Bild: einmal mit Bindung neu verschlüsseln
    try { const cur = await imgGet(id); if (cur && cur[kind] && cur[kind].a !== 1 && key === useKey) { cur[kind] = await sealImg(useKey, id, kind, bytes); await imgPut(cur); } } catch (e) {}
  }
  const url = URL.createObjectURL(new Blob([bytes], { type: "image/jpeg" }));
  if (cache !== false) imgUrlCache.set(ck, url);
  return url;
}
function clearImgCache() { for (const u of imgUrlCache.values()) { try { URL.revokeObjectURL(u); } catch (e) {} } imgUrlCache.clear(); clearWarm(); forgetCards(); }   // Vorschaubilder der Karten neu laden (seit 1.45.89)
/* Vorladen fürs Öffnen: die erste große Seite einer offenen Notiz liegt schon entschlüsselt bereit (nur im Arbeitsspeicher, höchstens 6, beim Sperren weg) */
const warm = new Map(), warming = new Set();
function warmImg(id) {
  if (!id || warm.has(id) || warming.has(id) || !key) return;
  warming.add(id);
  getImgUrl(id, "f", false).then(u => {
    warming.delete(id);
    if (!u) return;
    if (!key || warm.has(id)) { try { URL.revokeObjectURL(u); } catch (e) {} return; }
    warm.set(id, u);
    while (warm.size > 6) { const [k, v] = warm.entries().next().value; warm.delete(k); try { URL.revokeObjectURL(v); } catch (e) {} }
  }, () => warming.delete(id));
}
function takeWarm(id) { const u = warm.get(id); if (u) warm.delete(id); return u || null; }
function clearWarm() { for (const u of warm.values()) { try { URL.revokeObjectURL(u); } catch (e) {} } warm.clear(); }
function fillImg(el, id, kind) {
  const miss = () => { const m = h("span", { class: "imgmiss" }, tr("Bild fehlt")); if (el.parentNode) el.replaceWith(m); };
  const cached = imgUrlCache.get(id + ":" + kind);
  if (cached) { el.src = cached; return; }
  getImgUrl(id, kind).then(u => { if (u) el.src = u; else if (key) miss(); }, () => { if (key) miss(); });
}
let imgBusy = 0;
async function commitImages(list) {
  const ids = [], fresh = [];
  imgBusy++;
  try {
    for (const it of list) {
      if (it.pending) {
        await imgPut({ id: it.id, t: await sealImg(key, it.id, "t", it.t), f: await sealImg(key, it.id, "f", it.f) });
        it.pending = false;
        if (!it.g || !fresh.some(x => x.g === it.g)) fresh.push(it);   // je PDF nur die erste Seite
      }
      ids.push(it.id);
    }
  } finally { imgBusy--; }
  for (const it of fresh.slice(0, 4)) seedWarm(it.id, it.f);
  return ids;
}
/* Gerade gespeicherte Bilder liegen noch unverschlüsselt im Arbeitsspeicher: als vorbereitete große Ansicht
   merken, damit sie sich schon beim ersten Öffnen sofort zeigen (wie vorgeladene; beim Sperren verworfen). */
function seedWarm(id, bytes) {
  if (!key || !id || !bytes || warm.has(id)) return;
  warm.set(id, URL.createObjectURL(new Blob([bytes], { type: "image/jpeg" })));
  while (warm.size > 6) { const [k, v] = warm.entries().next().value; warm.delete(k); try { URL.revokeObjectURL(v); } catch (e) {} }
}
async function gcImages() {
  // Nur wenn der Tresor sicher abgelegt ist (seit 1.45.93): Läuft noch ein Speichern oder ist es gescheitert, könnte eine
  // Notiz zurückkommen, deren Bilder sonst schon weg wären
  if (!key || imgBusy || !imgAvailable() || persistPending || !storageOk) return;
  try {
    const keep = new Set(); for (const n of notes) for (const id of (n.img || [])) keep.add(id);
    for (const id of await imgIds()) if (!keep.has(id) && key && !imgBusy) await imgDel(id);
  } catch (e) {}
}
let gcT = 0;
function scheduleGc() { clearTimeout(gcT); gcT = setTimeout(gcImages, 9000); }
function imgTotal(extra) {
  let n = 0; for (const x of notes) n += (x.img || []).length;
  return n + (extra || 0);
}
function revokeUrls(list) { for (const it of list) if (it.url) { try { URL.revokeObjectURL(it.url); } catch (e) {} } }
let imgPick = null;
function pdfOk() {   // PDF anhängen: nur in der App (Android wandelt die Seiten um) und bei den erweiterten Funktionen
  try { const n = window.ChiffreNative; return advMode() && !!n && typeof n.pdfSupported === "function" && n.pdfSupported() === true; } catch (e) { return false; }
}
function pickPdf(list, after) {
  if (!imgAvailable()) { toast("Bilder werden hier nicht unterstützt."); return; }
  if (list.length >= IMG_MAX_PER_NOTE) { toast(tr("Höchstens {n} Bilder pro Notiz.", { n: IMG_MAX_PER_NOTE })); return; }
  imgPick = { list, after, pdf: true };
  $("pdfFile").click();
}
/* Rückmeldung von Android nach dem Umwandeln einer PDF: Fehler oder abgeschnittene Seiten */
window.chiffrePdf = (err, total, max, mb, tmb) => {   // tmb: Grenze für alle Seitenbilder zusammen (MB)
  if (err === "budget") toast(tr("Diese PDF ist zu umfangreich: Ihre Seiten ergäben zusammen mehr als {m} MB.", { m: tmb || 40 }), 4500);
  else if (err === "locked") toast("Diese PDF ist mit einem Passwort geschützt und kann nicht angehängt werden.", 4000);
  else if (err === "pages") toast(tr("Diese PDF hat {n} Seiten. Möglich sind höchstens {m}.", { n: total, m: max }), 4000);
  else if (err === "big") toast(tr("Diese PDF ist zu groß. Möglich sind höchstens {m} MB.", { m: mb || 30 }), 4000);
  else if (err === "size") toast("Die Größe dieser PDF lässt sich nicht feststellen. Speichere sie zuerst auf dem Gerät und versuche es dann noch einmal.", 5000);
  else if (err === "slow") toast("Das Lesen dieser PDF hat zu lange gedauert und wurde abgebrochen.", 4500);
  else if (err === "pdfbusy") toast("Eine frühere PDF wird noch gelesen oder hängt. Versuche es gleich noch einmal oder starte Chiffre neu.", 5000);
  else if (err) toast("Diese PDF kann nicht gelesen werden.", 4000);
};
function pickImages(capture, list, after) {
  if (!imgAvailable()) { toast("Bilder werden hier nicht unterstützt."); return; }
  if (list.length >= IMG_MAX_PER_NOTE) { toast(tr("Höchstens {n} Bilder pro Notiz.", { n: IMG_MAX_PER_NOTE })); return; }
  imgPick = { list, after };
  $(capture ? "camFile" : "imgFile").click();
}
async function onImgFiles(input) {
  const pick = imgPick; imgPick = null;
  const files = [...(input.files || [])]; input.value = "";
  const gen = lockGen, open = () => !!key && gen === lockGen;   // wird zwischendurch gesperrt, bleibt nichts zurück
  if (!pick || !files.length || !open()) { clearReadCaptures(files); return; }
  let total = imgTotal(pick.list.filter(x => x.pending).length + (pick.list === newImgs ? 0 : newImgs.length));
  if (pick.pdf) {   // PDF: ganz oder gar nicht. Erst alle Seiten einlesen, nur wenn alles klappt und Platz ist, kommt das Dokument dazu
    const free = Math.min(IMG_MAX_PER_NOTE - pick.list.length, IMG_MAX_TOTAL - total);
    if (files.length > free) {
      toast(free > 0 ? tr("Diese PDF hat {n} Seiten, in dieser Notiz ist noch Platz für {m} Bilder.", { n: files.length, m: free }) : tr("Höchstens {n} Bilder pro Notiz.", { n: IMG_MAX_PER_NOTE }), 4000);
      clearReadCaptures(files); return;
    }
    const g = "n" + uid(), got = [];
    let taken = false;
    try {
      for (const f of files) {
        const r = await processImage(f, IMG_PDF);
        if (!open()) return;
        got.push({ id: uid(), pending: true, g, t: r.t, f: r.f, url: URL.createObjectURL(new Blob([r.t], { type: "image/jpeg" })) });
      }
      pick.list.push(...got); taken = true;
      pick.after();
    } catch (e) {
      if (open()) toast("Diese PDF kann nicht gelesen werden.", 4000);
    } finally {
      // jeder Ausgang räumt auf: Zwischendateien weg, nicht übernommene Vorschaubilder freigeben
      clearReadCaptures(files);
      if (!taken) { revokeUrls(got); got.length = 0; }
    }
    return;
  }
  try {
    for (const f of files) {
      if (pick.list.length >= IMG_MAX_PER_NOTE) { toast(tr("Höchstens {n} Bilder pro Notiz.", { n: IMG_MAX_PER_NOTE })); break; }
      if (total >= IMG_MAX_TOTAL) { toast(tr("Insgesamt sind höchstens {n} Bilder möglich.", { n: IMG_MAX_TOTAL })); break; }
      try {
        const r = await processImage(f, IMG_FULL);
        if (!open()) return;
        pick.list.push({ id: uid(), pending: true, t: r.t, f: r.f, url: URL.createObjectURL(new Blob([r.t], { type: "image/jpeg" })) });
        total++;
      } catch (e) {
        const why = e && e.message;
        toast(why === "pixels" || why === "big" ? "Dieses Bild ist zu groß." : why === "format" ? "Dieses Bildformat wird nicht unterstützt." : "Dieses Bild kann nicht gelesen werden.");
      }
    }
    pick.after();
  } finally { clearReadCaptures(files); }
}
/* Ein Kamerafoto liegt unverschlüsselt im Cache der App, bis Chiffre es eingelesen hat: danach sofort löschen, ebenso beim Sperren. */
function clearCaptures() { try { const n = window.ChiffreNative; if (n && typeof n.clearCaptures === "function") n.clearCaptures(); } catch (e) {} }
/* Nach dem Einlesen nur genau diese Dateien löschen: ein anderer Import, der gerade läuft, bleibt unberührt.
   Ältere App ohne diese Funktion: wie bisher alles löschen. */
function clearReadCaptures(files) {
  try {
    const n = window.ChiffreNative; if (!n) return;
    if (typeof n.clearCaptureFiles !== "function") { clearCaptures(); return; }
    const names = (files || []).map(f => f && f.name).filter(x => /^(foto|pdf)-\d+(-\d+)?\.jpg$/.test(x || ""));
    if (names.length) n.clearCaptureFiles(names.join(","));
  } catch (e) {}
}
/* Bildlisten beim Schreiben: Seiten einer PDF tragen dieselbe Gruppe g und erscheinen als ein Stapel */
function imgListOf(n) {
  const g = new Map(); (n.pdf || []).forEach((grp, k) => grp.forEach(id => g.set(id, "p" + k)));
  return (n.img || []).map(id => g.has(id) ? { id, pending: false, g: g.get(id) } : { id, pending: false });
}
function pdfOfList(list) {
  const m = new Map();
  for (const it of list) if (it.g) { if (!m.has(it.g)) m.set(it.g, []); m.get(it.g).push(it.id); }
  return [...m.values()];
}
function removeImgAt(list, i) {   // ein Bild entfernen, bei einer PDF alle ihre Seiten
  const it = list[i]; if (!it) return [];
  if (!it.g) return list.splice(i, 1);
  const out = [];
  for (let k = list.length - 1; k >= 0; k--) if (list[k].g === it.g) out.unshift(...list.splice(k, 1));
  return out;
}
function pdfStack(im, pages) {   // Vorschau einer PDF: erste Seite als Stapel, darauf "PDF · n"
  return h("span", { class: "pdfst" }, im, h("span", { class: "pb", "aria-hidden": "true" }, pages > 1 ? "PDF · " + pages : "PDF"));
}
function imgThumbList(list, onRemove) {
  const seen = new Set(), out = [];
  list.forEach((it, i) => {
    if (it.g && seen.has(it.g)) return;
    const pages = it.g ? list.filter(x => x.g === it.g).length : 0;
    if (it.g) seen.add(it.g);
    const im = h("img", { class: "th", alt: it.g ? tr("PDF, {n} Seiten", { n: pages }) : tr("Bild {n}", { n: i + 1 }), draggable: "false" });
    if (it.url) im.src = it.url; else fillImg(im, it.id, "t");
    out.push(h("span", { class: "it" }, it.g ? pdfStack(im, pages) : im, h("button", { class: "x", type: "button", "aria-label": tr(it.g ? "PDF entfernen" : "Bild entfernen"), onclick: () => onRemove(i) }, "×")));
  });
  return out;
}
function thumbsNode(n, isOpen) {
  const ids = n.img || [];
  if (!ids.length) return null;
  const groups = n.pdf || [], inPdf = new Map();
  groups.forEach(g => g.forEach(id => inPdf.set(id, g)));
  const photos = ids.filter(id => !inPdf.has(id));
  const tiles = [];   // Fotos einzeln, jede PDF als ein Stapel an der Stelle ihrer ersten Seite
  for (const id of ids) {
    const g = inPdf.get(id);
    if (!g) tiles.push({ id, list: photos, i: photos.indexOf(id) });
    else if (g[0] === id) tiles.push({ id, list: g, i: 0, pages: g.length });
  }
  const max = isOpen ? tiles.length : 4;
  const box = h("span", { class: "imgs" });
  tiles.slice(0, max).forEach((t, k) => {
    const im = h("img", { class: "th", alt: t.pages ? tr("PDF, {n} Seiten", { n: t.pages }) : tr("Bild {n}", { n: k + 1 }), draggable: "false" });
    im.dataset.imgids = t.pages ? t.list.join(" ") : t.id;   // zum Zurückgleiten beim Schließen
    fillImg(im, t.id, "t");
    if (isOpen) { im.addEventListener("click", e => { e.stopPropagation(); openViewer(t.list, t.i, im); }); warmImg(t.id); }
    box.append(t.pages ? pdfStack(im, t.pages) : im);
  });
  if (tiles.length > max) box.append(h("span", { class: "more" }, "+" + (tiles.length - max)));
  return box;
}
/* Bildansicht: Antippen vergrößert, Pfeile blättern */
const iv = { ids: [], i: 0, open: false, seq: 0, url: "", anim: 0, pre: new Map(), swiped: 0, sliding: 0, busy: false, z: { s: 1, x: 0, y: 0 } };
/* Eigener Zoom der Bildansicht (1.45.78): zwei Finger vergrößern nur das Bild (bis 5-fach), ein Finger verschiebt dann den
   Ausschnitt. Die App selbst lässt sich nicht mehr vergrößern. Beim Blättern und Schließen geht es zurück auf Originalgröße. */
const IV_ZMAX = 5;
const ivZoomed = () => iv.z.s > 1.001;
function ivFit() {   // Größe des Bildes in Originalgröße (object-fit: contain) und der Fläche
  const st = $("imgStage"), big = $("imgBig"), W = st.clientWidth || window.innerWidth, H = st.clientHeight || window.innerHeight;
  const nw = big.naturalWidth || W, nh = big.naturalHeight || H, f = Math.min(W / nw, H / nh);
  return { W, H, w: nw * f, h: nh * f };
}
function ivZoomApply() {
  const z = iv.z, big = $("imgBig"), st = $("imgStage");
  if (!ivZoomed()) { z.s = 1; z.x = 0; z.y = 0; big.style.transform = ""; st.classList.remove("pz"); return; }
  const f = ivFit(), mx = Math.max(0, (f.w * z.s - f.W) / 2), my = Math.max(0, (f.h * z.s - f.H) / 2);   // am Rand bleibt das Bild stehen
  z.x = Math.min(mx, Math.max(-mx, z.x)); z.y = Math.min(my, Math.max(-my, z.y));
  st.classList.add("pz");
  big.style.transform = "translate(" + z.x + "px, " + z.y + "px) scale(" + z.s + ")";
}
function ivZoomReset() { iv.z = { s: 1, x: 0, y: 0 }; ivZoomApply(); }
// Gerät gedreht oder Fenstergröße geändert: den vergrößerten Ausschnitt wieder an den Rand anpassen
window.addEventListener("resize", () => { if (iv.open && ivZoomed()) ivZoomApply(); });
function initViewerZoom() {
  const stage = $("imgStage"), pts = new Map();
  let g = null;   // laufende Geste: Ausgangslage
  const begin = () => {
    const a = [...pts.values()], r = stage.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    if (a.length >= 2) {
      const mxp = (a[0].x + a[1].x) / 2, myp = (a[0].y + a[1].y) / 2, d = Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y) || 1;
      g = { two: true, d, s: iv.z.s, qx: (mxp - cx - iv.z.x) / iv.z.s, qy: (myp - cy - iv.z.y) / iv.z.s, cx, cy };   // Bildpunkt zwischen den Fingern
    } else if (a.length === 1 && ivZoomed()) {
      g = { two: false, px: a[0].x, py: a[0].y, x: iv.z.x, y: iv.z.y };
    } else g = null;
  };
  stage.addEventListener("pointerdown", e => {
    if (!iv.open) return;
    if (e.isPrimary) pts.clear();
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pts.size >= 2) ivPlace(0);   // ein angefangenes Wischen zurücknehmen
    begin();
  });
  stage.addEventListener("pointermove", e => {
    if (!pts.has(e.pointerId)) return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (!g || iv.busy) return;
    const a = [...pts.values()];
    if (g.two && a.length >= 2) {
      const mxp = (a[0].x + a[1].x) / 2, myp = (a[0].y + a[1].y) / 2, d = Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y) || 1;
      const s = Math.min(IV_ZMAX, Math.max(1, g.s * d / g.d));
      iv.z = { s, x: mxp - g.cx - g.qx * s, y: myp - g.cy - g.qy * s };   // der Punkt zwischen den Fingern bleibt unter ihnen
      ivZoomApply();
    } else if (!g.two && a.length === 1) {
      iv.z.x = g.x + (a[0].x - g.px); iv.z.y = g.y + (a[0].y - g.py);
      ivZoomApply();
    }
  });
  const end = e => {
    if (!pts.delete(e.pointerId)) return;
    if (iv.z.s < 1.05) ivZoomReset();   // fast Originalgröße: ganz zurück
    begin();   // ein Finger bleibt liegen: mit ihm weiter verschieben
  };
  stage.addEventListener("pointerup", end);
  stage.addEventListener("pointercancel", end);
}
const revokeUrl = u => { if (u) try { URL.revokeObjectURL(u); } catch (e) {} };
/* Bildansicht als kleines Karussell: links und rechts liegen die Nachbarbilder schon bereit (#imgPrevS, #imgNextS).
   Beim Wischen bewegen sich alle drei, so ist nie ein leeres Bild zu sehen. Fehlt ein großes Bild noch, steht solange die Vorschau da. */
const ivN = k => { const n = iv.ids.length; return iv.ids[((iv.i + k) % n + n) % n]; };
function ivPlace(dx, anim) {   // alle drei Bilder um dx Pixel verschieben
  const big = $("imgBig"), p = $("imgPrevS"), nx = $("imgNextS");
  big.style.transform = dx ? "translateX(" + dx + "px)" : "";
  p.style.transform = "translateX(calc(-100% + " + (dx || 0) + "px))";
  nx.style.transform = "translateX(calc(100% + " + (dx || 0) + "px))";
}
function setSides() {
  for (const [el, k] of [[$("imgPrevS"), -1], [$("imgNextS"), 1]]) {
    if (iv.ids.length < 2) { el.removeAttribute("src"); continue; }
    const id = ivN(k), full = iv.pre.get(id);
    if (full) { if (el.src !== full) el.src = full; el.dataset.id = id; continue; }
    const thumb = imgUrlCache.get(id + ":t");
    if (thumb) el.src = thumb; else el.removeAttribute("src");
    el.dataset.id = id;
    if (!thumb) getImgUrl(id, "t").then(u => { if (u && el.dataset.id === id && !iv.pre.has(id)) el.src = u; }, () => {});
  }
}
function prefetchViewer() {   // die Nachbarbilder schon entschlüsseln (nur solange die Ansicht offen ist)
  if (iv.ids.length < 2 || !iv.open) return;
  const want = new Set([ivN(1), ivN(-1)]); want.delete(iv.ids[iv.i]);
  for (const [id, u] of iv.pre) if (!want.has(id)) { revokeUrl(u); iv.pre.delete(id); }
  for (const id of want) if (!iv.pre.has(id)) getImgUrl(id, "f", false).then(u => {
    if (!u) return;
    if (!iv.open || iv.pre.has(id) || !(ivN(1) === id || ivN(-1) === id)) { revokeUrl(u); return; }
    iv.pre.set(id, u); setSides();
  }, () => {});
}
async function loadBig(id, my) {   // großes Bild für die Mitte; bis es da ist, bleibt das bisherige (oder die Vorschau) stehen
  const big = $("imgBig");
  let u = null;
  try { u = await getImgUrl(id, "f", false); } catch (e) {}
  if (my !== iv.seq || !iv.open || iv.ids[iv.i] !== id) { revokeUrl(u); return; }
  if (u) { revokeUrl(iv.url); iv.url = u; big.src = u; big.alt = tr("Bild {n}", { n: iv.i + 1 }); }
  else if (!big.getAttribute("src")) big.alt = tr("Bild fehlt");
}
function viewerLabels() {
  $("imgCount").textContent = iv.ids.length > 1 ? (iv.i + 1) + " / " + iv.ids.length : "";
  $("imgPrev").hidden = $("imgNext").hidden = iv.ids.length < 2;
}
async function slideViewer(d, fromDx) {   // um eine Seite weiter (d = 1) oder zurück (d = -1), mit Bewegung
  if (iv.ids.length < 2 || iv.busy) return;
  iv.busy = true;
  ivZoomReset();   // jede Seite beginnt in Originalgröße
  const big = $("imgBig"), incoming = d > 0 ? $("imgNextS") : $("imgPrevS");
  const w = $("imgStage").clientWidth || window.innerWidth, dx0 = fromDx || 0;
  try {
    if (!reducedMotion() && big.animate) {
      const dur = Math.max(140, Math.round(240 * (1 - Math.min(0.6, Math.abs(dx0) / w))));
      const opt = { duration: dur, easing: EASE_OUT, fill: "forwards" };
      const end = -d * w;
      const anims = [
        big.animate([{ transform: "translateX(" + dx0 + "px)" }, { transform: "translateX(" + end + "px)" }], opt),
        $("imgPrevS").animate([{ transform: "translateX(calc(-100% + " + dx0 + "px))" }, { transform: "translateX(calc(-100% + " + end + "px))" }], opt),
        $("imgNextS").animate([{ transform: "translateX(calc(100% + " + dx0 + "px))" }, { transform: "translateX(calc(100% + " + end + "px))" }], opt)];
      await Promise.all(anims.map(a => a.finished.catch(() => {})));
      if (!iv.open) { anims.forEach(a => a.cancel()); return; }
      // Mitte übernimmt das hereingeglittene Bild (schon geladen und dekodiert), dann alles zurück an seinen Platz
      const src = incoming.getAttribute("src");
      if (src) { big.src = src; try { await Promise.race([big.decode(), new Promise(r => setTimeout(r, 80))]); } catch (e) {} }   // dieselbe Adresse ist schon dekodiert, höchstens kurz warten
      ivPlace(0); anims.forEach(a => a.cancel());
    } else {
      const src = incoming.getAttribute("src"); if (src) big.src = src;
      ivPlace(0);
    }
    const oldId = iv.ids[iv.i], oldUrl = iv.url;
    iv.i = ((iv.i + d) % iv.ids.length + iv.ids.length) % iv.ids.length;
    const id = iv.ids[iv.i];
    // das große Bild der bisherigen Mitte wird zum Nachbarn, das vorgeladene des neuen wird die Mitte
    iv.url = iv.pre.get(id) || ""; iv.pre.delete(id);
    if (oldUrl && oldId !== id && (ivN(1) === oldId || ivN(-1) === oldId) && !iv.pre.has(oldId)) iv.pre.set(oldId, oldUrl); else if (oldUrl !== iv.url) revokeUrl(oldUrl);
    if (iv.url && big.getAttribute("src") !== iv.url) big.src = iv.url;
    big.alt = tr("Bild {n}", { n: iv.i + 1 });
    viewerLabels(); setSides(); prefetchViewer();
    const my = ++iv.seq;
    if (!iv.url) loadBig(id, my);
  } finally { iv.busy = false; }
}
function initViewerSwipe() {   // Wischen nach links oder rechts blättert, die Bilder folgen dem Finger
  const stage = $("imgStage");
  let x0 = null, y0 = 0, t0 = 0, dx = 0, pid = null, horiz = null;
  const down = new Set();
  stage.addEventListener("pointerdown", e => {
    if (e.isPrimary) down.clear();   // neue Berührung: Finger, deren Ende woanders lag, nicht mehr mitzählen
    down.add(e.pointerId);
    if (down.size > 1 || ivZoomed() || iv.ids.length < 2 || iv.busy) { if (horiz) ivPlace(0); x0 = null; return; }
    x0 = e.clientX; y0 = e.clientY; t0 = performance.now(); dx = 0; horiz = null; pid = e.pointerId;
  });
  stage.addEventListener("pointermove", e => {
    if (x0 === null || e.pointerId !== pid) return;
    const mx = e.clientX - x0, my = e.clientY - y0;
    if (horiz === null && Math.hypot(mx, my) > 8) horiz = Math.abs(mx) > Math.abs(my);
    if (!horiz) return;
    dx = mx; ivPlace(dx);
  });
  const end = e => {
    down.delete(e.pointerId);
    if (x0 === null || e.pointerId !== pid) return;
    x0 = null;
    if (!horiz) return;
    iv.swiped = Date.now();
    const w = stage.clientWidth || window.innerWidth, v = dx / Math.max(1, performance.now() - t0);
    if (e.type === "pointerup" && (Math.abs(dx) > w * 0.22 || (Math.abs(v) > 0.45 && Math.abs(dx) > 24))) { slideViewer(dx < 0 ? 1 : -1, dx); return; }
    const from = dx; ivPlace(0);   // zu kurz: zurückfedern
    if (!reducedMotion() && from && $("imgBig").animate) {
      const opt = { duration: 220, easing: EASE_OUT };
      $("imgBig").animate([{ transform: "translateX(" + from + "px)" }, { transform: "none" }], opt);
      $("imgPrevS").animate([{ transform: "translateX(calc(-100% + " + from + "px))" }, { transform: "translateX(-100%)" }], opt);
      $("imgNextS").animate([{ transform: "translateX(calc(100% + " + from + "px))" }, { transform: "translateX(100%)" }], opt);
    }
  };
  stage.addEventListener("pointerup", end);
  stage.addEventListener("pointercancel", end);
  stage.addEventListener("dragstart", e => e.preventDefault());   // Bilder nicht ziehen, das bricht das Wischen ab
  stage.addEventListener("selectstart", e => e.preventDefault());
}
/* Öffnen: erst wenn die Seite fertig entschlüsselt und dekodiert ist (kein schwarzes Bild), dann wächst sie aus der
   angetippten Vorschau auf Bildschirmgröße. Schließen: zurück in die Vorschau, wenn sie noch zu sehen ist. */
const sleepMs = ms => new Promise(r => setTimeout(r, ms));
function ivContentRect(img) {   // wo das Bild in seiner Fläche wirklich zu sehen ist (object-fit: contain)
  const b = img.getBoundingClientRect(), nw = img.naturalWidth || 1, nh = img.naturalHeight || 1;
  const s = Math.min(b.width / nw, b.height / nh), w = nw * s, h = nh * s;
  return { b, x: b.left + (b.width - w) / 2, y: b.top + (b.height - h) / 2, w, h };
}
function ivHeroFrames(img, thumb) {   // Anfangslage: das große Bild liegt genau auf der Vorschau. Nur transform: läuft flüssig auf der Grafikkarte
  const c = ivContentRect(img), t = thumb.getBoundingClientRect();
  if (!t.width || !t.height || !c.w || !c.h) return null;
  const s = Math.min(t.width / c.w, t.height / c.h);   // ganz in die Vorschau hinein, nichts ragt hinaus
  const ox = c.x - c.b.left + c.w / 2, oy = c.y - c.b.top + c.h / 2;   // Mitte des Bildes in der Fläche
  const tf = "translate(" + (t.left + t.width / 2 - (c.b.left + ox)) + "px, " + (t.top + t.height / 2 - (c.b.top + oy)) + "px) scale(" + s + ")";
  return { origin: ox + "px " + oy + "px", from: { transform: tf }, to: { transform: "none" } };
}
const ivTile = el => (el && el.closest(".pdfst")) || el;   // die ganze Vorschau samt Stapelrand und "PDF · 3"
function ivChrome(show, dur) {   // schwarzer Grund, Leiste oben und Pfeile ein- oder ausblenden (nur opacity)
  const sh = $("imgSheet"), parts = [sh.querySelector(".imgv-bg"), sh.querySelector(".imgv-top"), sh.querySelector(".imgv-nav")];
  const o = { duration: dur, easing: show ? EASE_IN : EASE_OUT, fill: "forwards" };
  return parts.filter(Boolean).map(el => el.animate([{ opacity: show ? 0 : 1 }, { opacity: show ? 1 : 0 }], o));
}
async function openViewer(ids, i, fromEl) {
  if (iv.open || iv.opening) return;
  iv.opening = true;
  const token = ++iv.anim, big = $("imgBig"), sh = $("imgSheet"), id = ids[i];
  try {
    iv.ids = ids.slice(); iv.i = i;
    revokeUrl(iv.url); iv.url = "";
    // 1. Seite holen: vorgeladen, sonst entschlüsseln (kurz warten), notfalls die Vorschau und die große später
    let u = takeWarm(id), late = null;
    if (!u) {
      const p = getImgUrl(id, "f", false).catch(() => null);
      u = await Promise.race([p, sleepMs(400).then(() => null)]);
      if (!u) late = p;
    }
    if (token !== iv.anim) { revokeUrl(u); if (late) late.then(revokeUrl); return; }
    const src = u || imgUrlCache.get(id + ":t") || (fromEl && fromEl.getAttribute("src")) || "";
    if (u) iv.url = u;
    if (src) { big.src = src; try { await Promise.race([big.decode(), sleepMs(400)]); } catch (e) {} }
    else big.removeAttribute("src");
    big.alt = tr("Bild {n}", { n: i + 1 });
    if (token !== iv.anim) return;
    // 2. Ansicht zeigen
    setTimeout(checkBack, 0);
    iv.open = true;
    sh.getAnimations().forEach(a => a.cancel()); sh.style.transform = "";
    viewerLabels(); ivZoomReset(); ivPlace(0);
    sh.hidden = false;
    // Nachbarseiten und Fokus erst nach der Bewegung: während sie läuft, soll nichts anderes rechnen oder dekodieren
    const settle = () => { if (token !== iv.anim || !iv.open) return; setSides(); prefetchViewer(); try { $("imgClose").focus({ preventScroll: true }); } catch (e) {} };
    const hero = !reducedMotion() && big.animate && fromEl && fromEl.isConnected && src ? ivHeroFrames(big, fromEl) : null;
    if (hero) {
      // Vorschau und Seite überblenden sich im ersten Drittel, kein harter Wechsel
      const tile = ivTile(fromEl); iv.heroFrom = tile;
      big.style.transformOrigin = hero.origin;
      const o = { duration: 320, easing: EASE_IN };
      const a = big.animate([Object.assign({ opacity: 0, offset: 0 }, hero.from), { opacity: 1, offset: 0.35 }, Object.assign({ opacity: 1, offset: 1 }, hero.to)], o);
      const ta = tile.animate([{ opacity: 1, offset: 0 }, { opacity: 0, offset: 0.35 }, { opacity: 0, offset: 1 }], Object.assign({ fill: "forwards" }, o));
      ivChrome(true, 280).forEach(x => x.finished.then(() => x.cancel(), () => {}));
      a.finished.then(() => { big.style.transformOrigin = ""; tile.style.opacity = "0"; ta.cancel(); settle(); }, settle);
    } else {
      if (!reducedMotion() && sh.animate) sh.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, easing: EASE_IN });
      settle();
    }
    // 3. Kam die große Seite zu spät: jetzt ohne Lücke einsetzen
    if (late) late.then(async x => {
      if (!x) { if (!big.getAttribute("src")) big.alt = tr("Bild fehlt"); return; }
      if (!iv.open || iv.ids[iv.i] !== id || iv.url) { revokeUrl(x); return; }
      const pre = new Image(); pre.src = x; try { await pre.decode(); } catch (e) {}
      if (!iv.open || iv.ids[iv.i] !== id || iv.url) { revokeUrl(x); return; }
      iv.url = x; big.src = x;
    });
  } finally { iv.opening = false; }
}
function closeViewer() {
  setTimeout(checkBack, 0);
  if (!iv.open) { iv.anim++; return; }   // noch beim Öffnen: abbrechen
  iv.open = false; iv.seq++;
  const sh = $("imgSheet"), big = $("imgBig"), token = ++iv.anim;
  const curId = iv.ids[iv.i];
  const done = () => {
    if (token !== iv.anim) return;
    sh.hidden = true; sh.getAnimations().forEach(a => a.cancel()); big.getAnimations().forEach(a => a.cancel());
    big.style.transformOrigin = ""; big.removeAttribute("src"); ivPlace(0);
    if (iv.heroFrom) { iv.heroFrom.getAnimations().forEach(x => x.cancel()); iv.heroFrom.style.opacity = ""; iv.heroFrom = null; }
    for (const x of [$("imgPrevS"), $("imgNextS")]) { x.removeAttribute("src"); x.dataset.id = ""; x.style.visibility = ""; }
    for (const el of sh.querySelectorAll(".imgv-bg, .imgv-top, .imgv-nav")) el.getAnimations().forEach(a => a.cancel());
    if (iv.url) { try { URL.revokeObjectURL(iv.url); } catch (e) {} iv.url = ""; }
    for (const u of iv.pre.values()) revokeUrl(u); iv.pre.clear();
  };
  if (reducedMotion() || !sh.animate) { done(); return; }
  const from = sh.style.transform || "none";   // nach dem Zurückwischen aus der Wischlage
  // Vorschau der aktuellen Seite noch auf dem Bildschirm? Dann dorthin zurückgleiten
  let target = null;
  const wasZoomed = ivZoomed(); ivZoomReset();   // vergrößert geschlossen: ohne Rückflug in die Vorschau
  if (from === "none" && !wasZoomed && big.getAttribute("src")) {
    for (const el of document.querySelectorAll("img.th[data-imgids]")) {
      if (!el.dataset.imgids.split(" ").includes(curId) || !el.isConnected || el.closest("[hidden]")) continue;
      const r = el.getBoundingClientRect();
      if (r.width && r.bottom > 0 && r.top < window.innerHeight) { target = el; break; }
    }
  }
  const hero = target ? ivHeroFrames(big, target) : null;
  if (hero) {
    const tile = ivTile(target);
    if (iv.heroFrom && iv.heroFrom !== tile) { iv.heroFrom.getAnimations().forEach(x => x.cancel()); iv.heroFrom.style.opacity = ""; }
    iv.heroFrom = tile; tile.style.opacity = "";
    big.style.transformOrigin = hero.origin;
    // weich abbremsend zurück in die Vorschau (wie beim Öffnen, nur rückwärts); nur transform und opacity
    // im letzten Drittel übernimmt die Vorschau: die Seite blendet aus, die Vorschau samt Rand ein
    const a = big.animate([Object.assign({ opacity: 1, offset: 0 }, hero.to), { opacity: 1, offset: 0.62 }, Object.assign({ opacity: 0, offset: 1 }, hero.from)], { duration: 300, easing: EASE, fill: "forwards" });
    tile.animate([{ opacity: 0, offset: 0 }, { opacity: 0, offset: 0.62 }, { opacity: 1, offset: 1 }], { duration: 300, easing: EASE, fill: "forwards" });
    const sh2 = $("imgSheet"), o = { duration: 240, easing: EASE, fill: "forwards" };
    for (const el of [sh2.querySelector(".imgv-bg"), sh2.querySelector(".imgv-top"), sh2.querySelector(".imgv-nav")]) if (el) el.animate([{ opacity: 1 }, { opacity: 0 }], o);
    for (const x of [$("imgPrevS"), $("imgNextS")]) x.style.visibility = "hidden";   // Nachbarn sofort weg, damit nichts mitgezeichnet wird
    a.onfinish = done;
    return;
  }
  const a = sh.animate([{ opacity: 1, transform: from }, { opacity: 0, transform: from === "none" ? "scale(0.97)" : from + " scale(0.94)" }], { duration: 200, easing: EASE_OUT, fill: "forwards" });
  a.onfinish = () => { done(); a.cancel(); };
}
function stepViewer(d) { slideViewer(d); }
/* Sicherung: Bilder liegen als schon verschlüsselte Blöcke in der Datei ("imgs") */
/* Ohne Passwort: die Sicherung wird mit dem Sicherungspasswort neu verschlüsselt (eigener Salt, Argon2id wie der Tresor).
   Der abgeleitete Schlüssel bleibt für die Sitzung im Speicher, damit nicht jede Sicherung neu rechnet. */
let bkCache = null;
async function bkKey() {
  const pw = nlBackupPw(); if (!pw) return null;
  if (bkCache && bkCache.pw === pw) return bkCache;
  const m = await freshMeta();
  bkCache = { pw, meta: m, key: await keyFor(pw, m) };
  return bkCache;
}
/* Bilder in Sicherungen (seit 1.45.85), drei Fälle:
   - Der Speicher liefert einen Eintrag nicht (Lesefehler, vorübergehend): Das Erstellen wirft einen Fehler mit code "img", die
     Sicherung wird nicht verwendet und später erneut versucht. Vorher wurde das Bild still weggelassen.
   - Den Eintrag gibt es nicht (mehr): übergangen, es fehlt nichts, was noch da wäre.
   - Der Eintrag ist beschädigt (unvollständig, oder ohne Passwort: die Prüfsumme stimmt beim Entschlüsseln nicht): Das Bild fehlt
     in der Sicherung, alles andere wird gesichert, und die Sicherung gilt als unvollständig (damaged). Abbrechen würde nichts
     retten, aber jede künftige Sicherung verhindern. Mit Passwort werden die Bilder verschlüsselt kopiert, ohne Schlüssel: Geprüft
     wird dort nur der Aufbau; ein Eintrag mit beschädigtem Inhalt wird unverändert mitkopiert. */
const IMG_DAMAGED = "damaged";
function bkImgErr() {
  const e = new Error(tr("Ein Bild ließ sich nicht lesen, deshalb wurde die Sicherung nicht gespeichert. Bitte versuche es gleich noch einmal."));
  e.code = "img";
  return e;
}
async function imgForBackup(id) {   // Eintrag; null = gibt es nicht (mehr); IMG_DAMAGED = unvollständig; wirft bei einem Lesefehler
  let rec;
  try { rec = await imgGet(id); } catch (e) { throw bkImgErr(); }
  if (rec === undefined || rec === null) return null;
  return imgRecOk(rec) ? rec : IMG_DAMAGED;
}
function imgsOf(list) { const s = new Set(); for (const n of list) for (const id of (n.img || [])) s.add(id); return [...s]; }
/* Der gespeicherte Tresor, nachdem alle laufenden Speichervorgänge geschrieben sind. raw und v stammen aus demselben Moment
   (kein await dazwischen), damit die Kennung „schon gesichert“ genau zu dem Stand passt, der in die Sicherung kommt. */
async function vaultNow() {
  await persistTail;
  return { raw: lsGet(STORE_KEY), v: loadVault() };
}
/* Merkt sich beim Aufruf sofort, was gesichert wird (Notizen, Schlüssel, Bild-Kennungen): lock() leert sie gleich danach.
   Ergebnis: eine Funktion, die aus dem gespeicherten Tresor die Sicherung baut: { v, damaged } (Kennungen beschädigter Bilder,
   die fehlen); null = geht gerade nicht. */
function backupJob(withImages) {
  const want = withImages !== false && imgAvailable();
  if (!noLock()) {   // mit Passwort: der gespeicherte Tresor und die schon verschlüsselten Bilder, unverändert
    const ids = want ? imgsOf(notes) : [];
    return async v => {
      if (!v) return null;
      const imgs = {}, damaged = [];
      for (const id of ids) {
        const rec = await imgForBackup(id);
        if (rec === IMG_DAMAGED) damaged.push(id);
        else if (rec) imgs[id] = { t: imgJson(rec.t), f: imgJson(rec.f) };
      }
      return { v: Object.keys(imgs).length ? Object.assign({}, v, { imgs }) : v, damaged };
    };
  }
  const startNotes = notes, startKey = key;   // ohne Passwort: mit dem Sicherungspasswort neu verschlüsselt
  return async () => {
    if (!startKey) return null;
    const bk = await bkKey(); if (!bk) return null;
    const v = await seal(bk.key, startNotes, bk.meta);
    const imgs = {}, damaged = [];
    if (!want) return { v, damaged };
    for (const id of imgsOf(startNotes)) {
      const rec = await imgForBackup(id);
      if (!rec) continue;
      if (rec === IMG_DAMAGED) { damaged.push(id); continue; }
      let tb, fb;
      try { tb = await openImg(startKey, id, "t", rec.t); fb = await openImg(startKey, id, "f", rec.f); }
      catch (e) { if (e && e.name === "OperationError") { damaged.push(id); continue; } throw e; }   // Prüfsumme stimmt nicht: beschädigt
      imgs[id] = { t: imgJson(await sealImg(bk.key, id, "t", tb)), f: imgJson(await sealImg(bk.key, id, "f", fb)) };
    }
    return { v: Object.keys(imgs).length ? Object.assign({}, v, { imgs }) : v, damaged };
  };
}
async function exportBackup(withImages) {   // { v, damaged }; null = geht gerade nicht; wirft (code "img") bei einem Lesefehler des Speichers
  const job = backupJob(withImages);
  return job((await vaultNow()).v);
}
async function exportVault(withImages) {   // nur der Inhalt der Sicherungsdatei
  const r = await exportBackup(withImages);
  return r ? r.v : null;
}
/* Wo beschädigte Bilder liegen: „in der Notiz „A““ oder „in den Notizen „A“, „B““ (höchstens drei); "" = keine Notiz gefunden.
   Notiztitel werden nur angezeigt, nie unverschlüsselt gespeichert; gemerkt werden höchstens die Bild-Kennungen. */
function damagedWhere(ids) {
  if (!key || !ids || !ids.length) return "";
  const q = l => LANG === "en" ? "“" + l + "”" : "„" + l + "“";
  const hit = notes.filter(n => (n.img || []).some(id => ids.includes(id))).slice(0, 3).map(noteLabel);
  if (!hit.length) return "";
  return hit.length === 1 ? tr("in der Notiz {name}", { name: q(hit[0]) }) : tr("in den Notizen {names}", { names: hit.map(q).join(", ") });
}
function damagedText(ids, lead) {   // lead: "file" (gerade gespeicherte Datei), "dir" (Sicherungsordner) oder "last" (Erinnerung)
  const n = ids.length, where = damagedWhere(ids);
  const head = lead === "dir" ? tr("Die Sicherung im Ordner ist unvollständig.") : lead === "last" ? tr("Deine letzte Sicherung ist unvollständig.") : tr("Die Sicherung ist gespeichert, aber unvollständig.");
  const what = !where ? tr(n === 1 ? "Ein beschädigtes Bild fehlt darin." : "{n} beschädigte Bilder fehlen darin.", { n })
    : tr(n === 1 ? "Ein beschädigtes Bild {where} fehlt darin." : "{n} beschädigte Bilder {where} fehlen darin.", { n, where });
  return head + " " + what + " " + tr("Alles andere ist gesichert. Entferne beschädigte Bilder aus ihren Notizen, dann ist die nächste Sicherung wieder vollständig.");
}
/* Bilder einer Sicherung: erst alle entschlüsseln und prüfen (nichts wird verändert), dann ablegen.
   Ergebnis: wie viele Bilder die Notizen erwarten und welche davon lesbar waren. */
// gen (seit 1.45.91): wird inzwischen gesperrt, hört das Entschlüsseln nach dem laufenden Bild auf und gibt nichts zurück.
// Die Aufrufer prüfen danach selbst und verwerfen alles; so bleiben aber keine weiteren Bilder entschlüsselt im Speicher.
async function openBackupImages(imgs, k, list, gen) {
  const out = []; let want = 0;
  const gone = () => gen !== undefined && gen !== lockGen;
  for (const note of list) for (const id of (note.img || [])) {
    if (gone()) { out.length = 0; return { want, ok: out, aborted: true }; }
    want++;
    const r = imgs && typeof imgs === "object" ? imgs[id] : null;
    if (!r || typeof r !== "object" || !r.t || !r.f || typeof r.t !== "object" || typeof r.f !== "object" || !imgFmtOk(r.t) || !imgFmtOk(r.f)) continue;   // unbekanntes Format: beschädigt
    try {
      const tb = await openImg(k, id, "t", imgFromJson(r.t));
      if (gone()) { out.length = 0; return { want, ok: out, aborted: true }; }
      out.push({ id, tb, fb: await openImg(k, id, "f", imgFromJson(r.f)) });
    } catch (e) {}
  }
  if (gone()) { out.length = 0; return { want, ok: out, aborted: true }; }
  return { want, ok: out };
}
async function storeBackupImages(ok, gen) {
  let n = 0;
  for (const x of ok) {
    if (gen !== undefined && gen !== lockGen) break;   // inzwischen gesperrt: nicht weiter ablegen
    try { await imgPut({ id: x.id, t: await sealImg(key, x.id, "t", x.tb), f: await sealImg(key, x.id, "f", x.fb) }); n++; } catch (e) {}
  }
  return n;
}
function imgLossToast(missing) {
  if (missing > 0) toast(missing === 1 ? tr("1 Bild konnte nicht übernommen werden.") : tr("{n} Bilder konnten nicht übernommen werden.", { n: missing }));
}
function strokePath(p) {
  let d = "M" + p[0] + " " + p[1];
  if (p.length === 2) return d + "L" + p[0] + " " + p[1];
  if (p.length === 4) return d + "L" + p[2] + " " + p[3];
  for (let i = 2; i + 1 < p.length; i += 2) {
    const mx = Math.round((p[i - 2] + p[i]) / 2), my = Math.round((p[i - 1] + p[i + 1]) / 2);
    d += "Q" + p[i - 2] + " " + p[i - 1] + " " + mx + " " + my;
  }
  return d + "L" + p[p.length - 2] + " " + p[p.length - 1];
}
function drawSvg(d, cls) {
  const NS = "http://www.w3.org/2000/svg";
  let x0 = DRAW_W, y0 = DRAW_H, x1 = 0, y1 = 0;
  for (const s of d.s) for (let i = 0; i + 1 < s.p.length; i += 2) {
    const r = DRAW_WIDTHS[s.w] / 2;
    x0 = Math.min(x0, s.p[i] - r); x1 = Math.max(x1, s.p[i] + r); y0 = Math.min(y0, s.p[i + 1] - r); y1 = Math.max(y1, s.p[i + 1] + r);
  }
  const pad = 24;
  x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(DRAW_W, x1 + pad); y1 = Math.min(DRAW_H, y1 + pad);
  const w = Math.max(120, x1 - x0), hh = Math.max(120, y1 - y0);
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", [Math.round(x0), Math.round(y0), Math.round(w), Math.round(hh)].join(" "));
  svg.setAttribute("preserveAspectRatio", "xMinYMin meet");
  svg.setAttribute("class", cls || "draw-prev");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", tr("Zeichnung"));
  for (const s of d.s) {
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", strokePath(s.p));
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", DRAW_COLORS[s.c] || "currentColor");
    path.setAttribute("stroke-width", String(DRAW_WIDTHS[s.w]));
    path.setAttribute("stroke-linecap", "round");
    path.setAttribute("stroke-linejoin", "round");
    svg.append(path);
  }
  return svg;
}
/* Zeichenblatt: Finger oder Stift, Radierer löscht nur das berührte Stück, Rückgängig geht Schritt für Schritt zurück */
const dr = { strokes: [], hist: [], c: 0, w: 1, erase: false, cur: null, onDone: null, armed: false, armT: 0, open: false };
function drawCtx() { return $("drawCanvas").getContext("2d"); }
function drawResize() {
  const cv = $("drawCanvas"), board = cv.parentElement, ds = $("drawSheet");
  const availW = Math.max(120, board.clientWidth - 12);
  // Abstand von oben innerhalb des Blatts messen: während es hereingleitet, ist es verschoben (sonst wird die Fläche winzig)
  const top = board.getBoundingClientRect().top - ds.getBoundingClientRect().top;
  const availH = Math.max(200, window.innerHeight - top - 230);
  const cw = Math.floor(Math.min(availW, availH * DRAW_W / DRAW_H));
  const ch = Math.floor(cw * DRAW_H / DRAW_W);
  const dpr = Math.min(3, window.devicePixelRatio || 1);
  cv.style.width = cw + "px"; cv.style.height = ch + "px";
  cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr);
  drawRedraw();
}
function drawRedraw() {
  const cv = $("drawCanvas"), ctx = drawCtx();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, cv.width, cv.height);
  const k = cv.width / DRAW_W;
  ctx.setTransform(k, 0, 0, k, 0, 0);
  ctx.lineCap = "round"; ctx.lineJoin = "round";
  const ink = getComputedStyle(cv).color;
  const all = dr.cur ? dr.strokes.concat([dr.cur]) : dr.strokes;
  for (const s of all) {
    if (!s.path || s.n !== s.p.length) { s.path = new Path2D(strokePath(s.p)); s.n = s.p.length; }
    ctx.strokeStyle = DRAW_COLORS[s.c] || ink;
    ctx.lineWidth = DRAW_WIDTHS[s.w];
    ctx.stroke(s.path);
  }
}
function drawPoint(e) {
  const r = $("drawCanvas").getBoundingClientRect();
  return [Math.max(0, Math.min(DRAW_W, Math.round((e.clientX - r.left) / r.width * DRAW_W))), Math.max(0, Math.min(DRAW_H, Math.round((e.clientY - r.top) / r.height * DRAW_H)))];
}
function drawPushHist() { dr.hist.push(dr.strokes); if (dr.hist.length > 100) dr.hist.shift(); }
function distSeg(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy;
  let u = l2 ? ((px - ax) * dx + (py - ay) * dy) / l2 : 0; u = Math.max(0, Math.min(1, u));
  return Math.hypot(px - (ax + u * dx), py - (ay + u * dy));
}
// Radierer: entfernt nur das Stück unter dem Finger. Getroffene Striche werden an der Stelle geteilt.
const ERASE_R = 22;
function densify(p) {
  const out = [p[0], p[1]];
  for (let i = 2; i + 1 < p.length; i += 2) {
    const ax = p[i - 2], ay = p[i - 1], bx = p[i], by = p[i + 1];
    const n = Math.floor(Math.hypot(bx - ax, by - ay) / 5);
    for (let k = 1; k <= n; k++) out.push(Math.round(ax + (bx - ax) * k / (n + 1)), Math.round(ay + (by - ay) * k / (n + 1)));
    out.push(bx, by);
  }
  return out;
}
function eraseStroke(s, pt) {
  const lim = ERASE_R + DRAW_WIDTHS[s.w] / 2;
  let hit = false;
  if (s.p.length === 2) hit = Math.hypot(pt[0] - s.p[0], pt[1] - s.p[1]) <= lim;
  else for (let i = 0; i + 3 < s.p.length && !hit; i += 2) hit = distSeg(pt[0], pt[1], s.p[i], s.p[i + 1], s.p[i + 2], s.p[i + 3]) <= lim;
  if (!hit) return null;
  const q = densify(s.p), out = [];
  let run = [];
  const flush = () => { if (run.length) { out.push({ c: s.c, w: s.w, p: run }); run = []; } };
  for (let i = 0; i + 1 < q.length; i += 2) {
    if (Math.hypot(pt[0] - q[i], pt[1] - q[i + 1]) <= lim) flush(); else run.push(q[i], q[i + 1]);
  }
  flush();
  return out;
}
function drawEraseAt(pt) {
  let changed = false;
  const next = [];
  for (const s of dr.strokes) {
    const r = eraseStroke(s, pt);
    if (r === null) next.push(s); else { changed = true; for (const x of r) next.push(x); }
  }
  if (changed) {
    if (!dr.erasedNow) { drawPushHist(); dr.erasedNow = true; }
    dr.strokes = next; drawRedraw(); drawButtons();
  }
}
// Schnelles Wischen überspringt Punkte: entlang der Strecke zwischen zwei Messpunkten radieren
function drawEraseTo(pt) {
  const from = dr.lastE || pt;
  const n = Math.max(1, Math.ceil(Math.hypot(pt[0] - from[0], pt[1] - from[1]) / (ERASE_R / 2)));
  for (let k = 1; k <= n; k++) drawEraseAt([from[0] + (pt[0] - from[0]) * k / n, from[1] + (pt[1] - from[1]) * k / n]);
  dr.lastE = pt;
}
function drawButtons() {
  $("drawUndo").disabled = dr.hist.length === 0;
  $("drawClear").disabled = dr.strokes.length === 0;
  $("drawErase").setAttribute("aria-pressed", String(dr.erase));
  $("drawColors").querySelectorAll(".sw").forEach(b => b.setAttribute("aria-pressed", String(!dr.erase && Number(b.dataset.i) === dr.c)));
  $("drawWidths").querySelectorAll(".chip").forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.i) === dr.w)));
}
function buildDrawTools() {
  $("drawColors").replaceChildren(...DRAW_NAMES.map((name, i) => {
    const b = h("button", { class: "sw", type: "button", "data-i": String(i), "aria-label": tr(name), "aria-pressed": "false",
      onclick: () => { dr.c = i; dr.erase = false; drawButtons(); } });
    b.style.setProperty("--swc", DRAW_COLORS[i] || "var(--on-surface)");
    return b;
  }));
  $("drawWidths").replaceChildren(...DRAW_WNAMES.map((name, i) => h("button", { class: "chip", type: "button", "data-i": String(i), "aria-pressed": "false",
    onclick: () => { dr.w = i; drawButtons(); } }, tr(name))));
  drawButtons();
}
function openDraw(initial, onDone) {
  setTimeout(checkBack, 0);
  dr.strokes = initial ? initial.s.map(s => ({ c: s.c, w: s.w, p: s.p.slice() })) : [];
  dr.hist = []; dr.cur = null; dr.erase = false; dr.onDone = onDone; dr.armed = false; dr.open = true;
  buildDrawTools();
  const ds = $("drawSheet"); ds.getAnimations().forEach(x => x.cancel()); dr.anim = (dr.anim || 0) + 1;
  try { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); } catch (e) {}   // Tastatur zu, damit die Fläche die volle Höhe bekommt
  ds.hidden = false; ds.scrollTop = 0;
  drawResize();
  $("drawDone").focus();
  if (!reducedMotion() && ds.animate) { const a = ds.animate([{ transform: "translateY(100%)" }, { transform: "none" }], { duration: 380, easing: EASE_IN }); a.onfinish = () => { if (dr.open) drawResize(); }; }
}
function closeDraw(apply) {
  setTimeout(checkBack, 0);
  if (!dr.open) return;
  const result = apply ? cleanDraw({ s: dr.strokes }) : undefined;
  dr.open = false; dr.cur = null; dr.strokes = []; dr.hist = []; clearTimeout(dr.armT); dr.armed = false;
  const ds = $("drawSheet"), token = dr.anim = (dr.anim || 0) + 1;
  if (reducedMotion() || !ds.animate) ds.hidden = true;
  else { const from = ds.style.transform || "none"; const a = ds.animate([{ transform: from }, { transform: "translateY(100%)" }], { duration: 240, easing: EASE_OUT, fill: "forwards" }); a.onfinish = () => { if (token === dr.anim) ds.hidden = true; a.cancel(); }; }
  const f = dr.onDone; dr.onDone = null;
  if (apply && f) f(result);
}
function drawCancel() {
  if (dr.hist.length && !dr.armed) {
    dr.armed = true; toast("Nochmal tippen, um die Änderungen zu verwerfen.");
    clearTimeout(dr.armT); dr.armT = setTimeout(() => { dr.armed = false; }, 3500); return;
  }
  closeDraw(false);
}
function initDraw() {
  const cv = $("drawCanvas");
  cv.addEventListener("pointerdown", e => {
    if (dr.cur || dr.erasing) return;
    e.preventDefault();
    try { cv.setPointerCapture(e.pointerId); } catch (_) {}
    dr.pid = e.pointerId;
    const pt = drawPoint(e);
    if (dr.erase) { dr.erasing = true; dr.erasedNow = false; dr.lastE = null; drawEraseTo(pt); }
    else { dr.cur = { c: dr.c, w: dr.w, p: [pt[0], pt[1]] }; drawRedraw(); }
  });
  cv.addEventListener("pointermove", e => {
    if (e.pointerId !== dr.pid) return;
    if (dr.erasing) { e.preventDefault(); drawEraseTo(drawPoint(e)); return; }
    if (!dr.cur) return;
    e.preventDefault();
    const evs = typeof e.getCoalescedEvents === "function" ? e.getCoalescedEvents() : [];
    for (const ev of (evs.length ? evs : [e])) {
      const pt = drawPoint(ev), p = dr.cur.p;
      if (p.length >= 8000) break;
      if (Math.hypot(pt[0] - p[p.length - 2], pt[1] - p[p.length - 1]) >= 3) p.push(pt[0], pt[1]);
    }
    drawRedraw();
  });
  const end = e => {
    if (e.pointerId !== dr.pid) return;
    if (dr.erasing) { dr.erasing = false; dr.erasedNow = false; dr.lastE = null; return; }
    if (!dr.cur) return;
    drawPushHist();
    dr.strokes = dr.strokes.concat([dr.cur]); dr.cur = null;
    drawRedraw(); drawButtons();
  };
  cv.addEventListener("pointerup", end); cv.addEventListener("pointercancel", end);
  cv.addEventListener("contextmenu", e => e.preventDefault());
  $("drawErase").addEventListener("click", () => { dr.erase = !dr.erase; drawButtons(); });
  $("drawUndo").addEventListener("click", () => { if (dr.hist.length) { dr.strokes = dr.hist.pop(); drawRedraw(); drawButtons(); } });
  $("drawClear").addEventListener("click", () => { if (dr.strokes.length) { drawPushHist(); dr.strokes = []; drawRedraw(); drawButtons(); } });
  $("drawDone").addEventListener("click", () => closeDraw(true));
  $("drawCancel").addEventListener("click", drawCancel);
  window.addEventListener("resize", () => { if (dr.open) drawResize(); });
  if (window.visualViewport) window.visualViewport.addEventListener("resize", () => { if (dr.open) drawResize(); });
}
/* Neue Notiz: Zeichnung anhängen */
let newDraw = null, newRepeat = "";
let newImgs = [];
let newLinks = [];
function refreshNewLinks() {}
function onNewLinkPicked(id) {
  const tgt = notes.find(x => x.id === id); if (!tgt) return;
  const l = noteLabel(tgt);
  const ex = newLinks.find(e => e.i === id); if (ex) ex.l = l; else newLinks.push({ i: id, l });
  insertLinkText($("composer"), l);
}
function pickNewLink() { openLinkPicker(null, newLinks, onNewLinkPicked); }
function refreshNewDraw() {
  const ib = $("imgNewBox");
  ib.replaceChildren(...imgThumbList(newImgs, i => { revokeUrls(removeImgAt(newImgs, i)); refreshNewDraw(); }));
  ib.hidden = !newImgs.length;
  const box = $("drawNewBox");
  box.replaceChildren();
  box.hidden = !newDraw;
  if (newDraw) box.append(drawSvg(newDraw, "draw-prev"), h("button", { class: "btn small", type: "button", onclick: () => { newDraw = null; refreshNewDraw(); } }, tr("Zeichnung entfernen")));
  $("drawNew").textContent = tr(newDraw ? "Zeichnung bearbeiten" : "Zeichnen");
  $("addBtn").disabled = !($("composer").value.trim() || $("titleNew").value.trim() || newDraw || newImgs.length);
}
const ABOUT = { version: "1.47.0", name: "Andree Wijchers", mail: "chiffre@tuta.com", web: "chiffre.me", repo: "github.com/phone-company/chiffre" };
function copyPlain(text) {
  const n = window.ChiffreNative;
  if (n && typeof n.copyText === "function") {
    try { n.copyText(text); toast("Kopiert"); } catch (e) { toast("Kopieren nicht möglich."); }
    return;
  }
  navigator.clipboard.writeText(text).then(() => toast("Kopiert"), () => toast("Kopieren nicht erlaubt."));
}
/* Einstellungen: Gruppen mit Statuszeile. In Einfach bleibt alles wie gehabt (Gruppen offen, Titel versteckt). */
function refreshGroups() {
  const set = (id, t) => { const e = $(id); if (e) e.textContent = t; };
  const simple = !advMode(), root = document.documentElement, was = root.classList.contains("simple");
  root.classList.toggle("simple", simple);
  document.querySelectorAll(".grp").forEach(g => { g.open = true; });   // 1.45.98: feste Abschnitte auf der Seite „Sicherheit“
  set("advTitle", tr(simple ? "Weitere Sicherheitsoptionen" : "Notfall"));
  const n = bioNative();
  let st = 0, on = false;
  try { if (n) { st = n.biometricStatus(); on = !!n.biometricEnabled(); } } catch (e) {}
  const d = lockDelay();
  const unlock = [tr(d === 0 ? "Sperre sofort" : d === 60 ? "Sperre nach 1 Minute" : "Sperre nach 5 Minuten")];
  if (n && st === 2) { unlock.push(tr(on ? "Fingerabdruck an" : "Fingerabdruck aus")); if (on && bioCodeOn()) unlock.push(tr("Code an")); }
  set("grpUnlockSum", unlock.join(" · "));
  const pe = pwEveryDays();
  set("grpPwSum", n && st === 2 && on ? (pe === 0 ? tr("Passwortabfrage nie") : pe === 7 ? tr("Passwortabfrage jede Woche") : tr("Passwortabfrage alle {n} Wochen", { n: pe / 7 })) : tr("Passwort ändern"));
  const w = wipeAfter(), emerg = [];
  if (!simple && n && st === 2 && on && bioCodeOn() && duressOn()) emerg.push(tr("Zerstörungscode an"));
  if (w > 0) emerg.push(tr("Löschen nach {n} Fehlversuchen", { n: w }));
  set("advSum", emerg.join(" · "));
  // Löschen nach Fehlversuchen nur in Erweitert (für Einsteiger zu riskant); ist es schon an, bleibt es sichtbar, damit man es ausschalten kann
  const ap = $("advPanel"); if (ap) ap.hidden = simple && w === 0;
  try { refreshNoLockUI(); } catch (e) {}
  const bkSet = !!lsGet("chiffre.bkDirSet");
  try { syncSecRows(); } catch (e) {}
  set("bkDirSum", !bkSet ? tr("Nicht eingerichtet") : lsGet("chiffre.bkDirErr") ? tr("Fehler, Ordner prüfen") : bkDirWarnIds().length ? tr("Unvollständig, siehe Hinweis") : bkDirMode() === "hand" ? tr("An, nur von Hand") : tr("An, beim Sperren"));
}
function refreshSetSums() {
  const set = (id, t) => { const e = $(id); if (e) e.textContent = t; };
  // In Einfach nennt die Zeile nur, was dort einstellbar ist, und dazu, was von Erweitert her abweicht (etwa Papier oder nach Ablauf)
  const simple = !advMode(), pm0 = paletteMode(), th = themeMode();
  const pal = pm0 === "paper" ? "Papier" : pm0 === "graphite" ? "Graphit" : !dynAvail || (simple && pm0 === "dynamic") ? "" : pm0 === "green" ? "Chiffre-Grün" : "Hintergrundbild";
  set("sumTheme", [tr(th === "light" ? "Hell" : th === "dark" ? "Dunkel" : "System"), pal && tr(pal), oledMode() && tr("Echtes Schwarz")].filter(Boolean).join(" · "));
  const view = tr(viewMode() === "tiles" ? "Kacheln" : viewMode() === "compact" ? "Kompakt" : "Liste");
  set("sumList", viewMode() === "focus" ? tr("Fokus")   // Fokus hat eine feste Reihenfolge, die Sortierung spielt dort keine Rolle
    : sortMode() === "expiry" ? view + " · " + tr("nach Ablauf") : sortMode() === "alpha" ? view + " · A–Z" : simple ? view : view + " · " + tr("nach Bearbeitung"));
  const rOn = $("remindToggle") && $("remindToggle").checked, mOn = $("morningToggle") && $("morningToggle").checked && !$("morningWrap")?.hidden;
  set("sumRemind", tr(!rOn ? "Aus" : mOn ? "An · mit Morgen-Überblick" : "An"));
  set("sumBackup", $("bkLast").textContent || tr("Exportieren und wiederherstellen"));
  set("sumAbout", tr("Version") + " " + ABOUT.version);
  refreshGroups();
  set("sumSec", noLock() ? tr("Ohne Passwort") : ($("grpUnlockSum") && $("grpUnlockSum").textContent) || tr("Sperre, Fingerabdruck, Passwort"));   // Zustand wie bei den anderen Bereichen
}
let menuAnim = null;
let keyLevelsLater = false;
/* Sperrbildschirm (seit 1.47.0): wie die Einstellungen. Fehlen nur ein paar Pixel (große Schrift, kleines Handy), rücken Innenabstand
   und Abstände der Karte etwas zusammen (Klasse lock-fit an html), damit nichts um einen Hauch wackelt. Gemessen wird nur im Zustand
   mit Passwortfeld; das Code-Tastenfeld übernimmt danach die Größe dieser Karte (showCodeBox) und wird währenddessen nicht umgestellt.
   Ist der Überstand größer, bleibt alles, wie es ist, und die Seite scrollt normal. */
const LOCK_FIT_PX = 56;   // so viel sparen die engeren Abstände ungefähr (Innenabstand oben/unten, Abstände in der Karte und darüber)
function fitLock() {
  const lv = $("lockView"), root = document.documentElement;
  if (!lv || lv.hidden || codePending || !$("codeBox").hidden) return;
  const was = root.classList.contains("lock-fit");
  root.classList.remove("lock-fit");
  const over = document.scrollingElement.scrollHeight - innerHeight;
  const fit = over > 0 && over <= LOCK_FIT_PX;
  root.classList.toggle("lock-fit", fit);
  if (fit !== was) diag("sperre-passend", (fit ? "an" : "aus") + ", ueberstand " + over + " px");
}
function initLockFit() {
  const lv = $("lockView"); if (!lv) return;
  if (typeof ResizeObserver === "function") new ResizeObserver(() => fitLock()).observe(lv);
  window.addEventListener("resize", () => requestAnimationFrame(fitLock));
}
/* Einstellungen, Übersicht (seit 1.47.0): fehlen nur ein paar Pixel, damit sie auf den Bildschirm passt, rücken die Abstände über den
   Abschnittsüberschriften und unten etwas zusammen (Klasse fit). Sonst ließ sich die Seite um diesen Hauch verschieben, das wirkte
   unruhig. Reicht das nicht, rücken in Stufe 2 auch die Abstände zwischen den Karten zusammen (Klasse fit2). Ist der Überstand
   größer (kleiner Bildschirm, große Schrift), bleibt alles, wie es ist, und die Seite scrollt normal.
   Abgeschnitten wird nie etwas. Gemessen wird bei jeder Größenänderung des Inhalts und des Fensters. */
const MENU_FIT_MAX = 120;   // darüber scrollt die Übersicht normal (kleiner Bildschirm, große Schrift)
let menuFitLog = "";
// Probiert die Stufen an einem Fenster (dem echten oder dem Abbild der Übersicht) und lässt die passende stehen.
// Beim Ausprobieren wird das Fenster kurz kürzer; Android kürzt dann den Scrollstand und gibt ihn danach nicht zurück.
// Deshalb merken und wieder setzen (seit 1.47.0, sonst sprang die Übersicht bei großer Schrift nach dem Zurückkehren).
function fitTry(el, names) {
  const y = el.scrollTop;
  const set = n => { names.forEach((c, i) => el.classList.toggle(c, i < n)); return el.scrollHeight - el.clientHeight; };
  const over = set(0);
  let lvl = 0, rest = over;
  if (over > 0 && over <= MENU_FIT_MAX) for (let n = 1; n <= names.length && rest > 0; n++) { lvl = n; rest = set(n); }
  if (lvl && rest > 0) { lvl = 0; rest = set(0); }   // passt auch so nicht: dann lieber normale Abstände und normales Scrollen
  if (el.scrollTop !== y) el.scrollTop = y;
  return { lvl, over, rest };
}
function fitMenu() {
  const sh = $("menuSheet"); if (!sh || sh.hidden || !sh.clientHeight) return;
  // Übersicht: Stufe 1 (Abstände über den Überschriften, unten), Stufe 2 (dazu die Abstände zwischen den Karten).
  // Unterseite (seit 1.47.0, etwa Sicherheit, Benachrichtigungen): eine Stufe (Abstände über den Zwischenüberschriften, unten).
  // Nur die Klassen der jetzigen Seite umschalten: Die Stufe der Übersicht bleibt stehen, während eine Unterseite offen ist
  // (ihre Regeln gelten nur ohne in-sub). So sieht das Abbild hinter dem Zurückwischen genau aus wie die Übersicht danach,
  // und beim Zurückkehren springt nichts.
  const sub = sh.classList.contains("in-sub");
  const { lvl, over, rest } = fitTry(sh, sub ? ["sfit"] : ["fit", "fit2"]);
  const page = sub ? ((sh.querySelector("details.sub-open") || {}).id || "unterseite") : "uebersicht";
  const k = page + "|" + lvl + "|" + over + "|" + sh.clientHeight;
  if (k !== menuFitLog) { menuFitLog = k; diag("einstellungen-passend", page + ", stufe " + lvl + ", ueberstand " + over + " px, danach " + Math.max(0, rest) + " px, hoehe " + sh.clientHeight); }
}
function initMenuFit() {
  const sh = $("menuSheet"); if (!sh) return;
  const wrap = sh.querySelector(".wrap");
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => fitMenu());
    ro.observe(sh); if (wrap) ro.observe(wrap);
  }
  window.addEventListener("resize", () => requestAnimationFrame(fitMenu));
  // geöffnet, geschlossen, Unterseite auf oder zu; das eigene Umschalten von fit zählt nicht (sonst liefe es im Kreis)
  const strip = v => (v || "").split(/\s+/).filter(c => c && c !== "fit" && c !== "fit2" && c !== "sfit").sort().join(" ");
  new MutationObserver(ms => { if (ms.some(m => m.attributeName === "hidden" || strip(m.oldValue) !== strip(sh.className))) requestAnimationFrame(fitMenu); })
    .observe(sh, { attributes: true, attributeFilter: ["hidden", "class"], attributeOldValue: true });
}
function openMenu() {
  nbarOff();   // die Android-Leiste sofort weg, die der Seite übernimmt (seit 1.46.2)
  try { refreshAdvActive(); } catch (e) {}
  setTimeout(checkBack, 0);
  const sh = $("menuSheet");
  { const at = $("advToggle"); if (at) at.checked = advMode(); refreshAdvNote(); }
  if (menuAnim) { menuAnim.cancel(); menuAnim = null; }
  sh.hidden = false;
  // Der Schlüsselspeicher (Sicherheitsstufe von Fingerabdruck und "Ohne Passwort") ist die langsamste Abfrage. Bis 1.45.90 lief sie hier
  // zweimal, bevor das Menü hereingleiten konnte. Jetzt einmal (in refreshBio), und ist der Bereich Sicherheit zugeklappt (die Zeile
  // also nicht zu sehen), erst nach dem Hereingleiten oder sobald er aufgeklappt wird (seit 1.45.91).
  const sp = $("secPanel"), later = !reducedMotion() && !!sh.animate && !!sp && !sp.open;
  keyLevelsLater = later;
  refreshSetSums();
  sh.scrollTop = 0;
  try { refreshBio(); } finally { keyLevelsLater = false; }
  refreshRemindStatus();
  $("menuClose").focus({ preventScroll: true });
  // Das Menü gleitet von rechts herein (bei "Animationen entfernen" sofort)
  if (!reducedMotion() && sh.animate) {
    const a = sh.animate([{ transform: "translateX(100%)" }, { transform: "none" }], { duration: 380, easing: EASE_IN });
    menuAnim = a; a.onfinish = a.oncancel = () => { if (menuAnim === a) menuAnim = null; };
    if (later) {
      let done = false;
      const run = () => { if (done) return; done = true; sp.removeEventListener("toggle", run); if (!sh.hidden) { try { refreshKeyLevels(); } catch (e) {} } };
      a.finished.then(run, run); sp.addEventListener("toggle", run);
    }
  }
}
/* Einstellungen (1.45.98): ein Bereich öffnet sich als eigene Seite. Zurück (Pfeil, Wischen, Android) führt zur Übersicht. */
function menuSub() { return document.querySelector("#menuSheet details.panel.sub-open"); }
function openSub(d) {
  subAnimStop();
  const sh = $("menuSheet");
  document.querySelectorAll("#menuSheet .setcard > details.panel").forEach(x => { if (x !== d) { x.open = false; x.classList.remove("sub-open"); } });
  sh._subY = sh.scrollTop;
  d.classList.add("sub-open"); d.open = true; sh.classList.add("in-sub");
  const st = d.querySelector(":scope > summary .st"); $("subHead").textContent = st ? st.textContent : "";
  $("menuClose").setAttribute("aria-label", tr("Zurück"));
  sh.scrollTop = 0; try { refreshSubHelp(); syncSecRows(); } catch (e) {}
  document.querySelectorAll("#menuSheet .set-group").forEach(g => g.classList.toggle("sub-host", g.contains(d)));   // statt :has(), auch für ältere WebViews
  if (!reducedMotion() && d.animate) d.animate([{ opacity: 0, transform: "translateX(24px)" }, { opacity: 1, transform: "none" }], { duration: 240, easing: "cubic-bezier(0.2, 0, 0, 1)" });
  setTimeout(checkBack, 0);
}
/* Unterseite verlassen per Zurück (Wischen, Pfeil, Zurück-Taste), seit 1.46.1: wie bei einer Notiz über der Liste gleitet die ganze
   Seite hinaus, und dahinter liegt schon die Übersicht. Die Übersicht dahinter ist ein stilles Abbild (subUnder): nicht bedienbar,
   für Vorlesehilfen verborgen; es steht im Dokument hinter dem echten Fenster, so findet jede Suche zuerst das echte. Am Ende
   wechselt das echte Fenster auf die Übersicht und das Abbild verschwindet im selben Bild. Ein zweites Zurück währenddessen tut nichts. */
let subAnim = null, subUnder = null;
function subAnimStop() { const a = subAnim; subAnim = null; if (a) a.cancel(); }
function subUnderShow() {
  const sh = $("menuSheet");
  if (subUnder || sh.hidden || !menuSub()) return subUnder;
  const u = sh.cloneNode(true);
  const src = sh.querySelectorAll("input, select, textarea"), dst = u.querySelectorAll("input, select, textarea");
  src.forEach((e, i) => { const t = dst[i]; if (!t) return; if (e.type === "checkbox" || e.type === "radio") t.checked = e.checked; else t.value = e.value; });
  u.classList.remove("in-sub");
  u.querySelectorAll("details.panel.sub-open").forEach(x => { x.classList.remove("sub-open"); x.open = false; });
  u.querySelectorAll(".sub-host").forEach(x => x.classList.remove("sub-host"));
  const hd = u.querySelector(".sub-head"); if (hd) hd.textContent = "";
  u.removeAttribute("role"); u.removeAttribute("aria-modal"); u.removeAttribute("aria-labelledby"); u.setAttribute("aria-hidden", "true"); u.inert = true;
  u.classList.add("sub-under"); u.style.zIndex = "9"; u.style.pointerEvents = "none";
  sh.after(u);
  // Die Stufe der Übersicht am Abbild neu bestimmen: Wurde in der Unterseite etwas geändert, das ihre Höhe ändert (etwa die
  // Schriftgröße in Anzeige), passt die alte Stufe nicht mehr. Die echte Übersicht übernimmt sie (dort gilt sie erst ohne in-sub).
  try { fitTry(u, ["fit", "fit2"]); ["fit", "fit2"].forEach(c => sh.classList.toggle(c, u.classList.contains(c))); } catch (e) {}
  u.scrollTop = sh._subY || 0;
  subUnder = u;
  return u;
}
function subUnderDrop() { const u = subUnder; subUnder = null; if (u) u.remove(); }
function leaveSub() {
  const d = menuSub(), sh = $("menuSheet"); if (!d) return false;
  if (subAnim) return true;
  if (reducedMotion() || !sh.animate) { subUnderDrop(); return closeSub(); }
  subUnderShow();
  const from = sh.style.transform || "none", swiped = !!backOut, dir = swiped && backOut.edge ? -1 : 1;
  backExitLook(sh, swiped ? (sh.style.borderRadius || "28px") : "", sh.style.boxShadow);
  const a = sh.animate(backExitFrames(from, dir * sh.offsetWidth * 0.62), { duration: BACK_MS, easing: BACK_EASE, fill: "forwards" });
  subAnim = a;
  a.onfinish = () => {
    if (subAnim !== a) return;
    subAnim = null;
    if (menuSub() === d && !sh.hidden) closeSub();   // das echte Fenster zeigt jetzt die Übersicht, genau wie das Abbild dahinter
    a.cancel(); backExitDone(sh); subUnderDrop();
  };
  a.oncancel = () => { if (sh._exiting) backExitDone(sh); subUnderDrop(); };
  return true;
}
function closeSub() {
  subAnimStop(); subUnderDrop();
  const d = menuSub(), sh = $("menuSheet"); if (!d) return false;
  d.classList.remove("sub-open"); d.open = false; sh.classList.remove("in-sub");
  $("subHead").textContent = ""; $("menuClose").setAttribute("aria-label", tr("Schließen")); try { refreshSubHelp(); } catch (e) {}
  sh.scrollTop = sh._subY || 0;
  const sm = d.querySelector(":scope > summary"); try { sm.focus({ preventScroll: true }); } catch (e) {}
  setTimeout(checkBack, 0);
  return true;
}
function closeMenu() {
  genClear("genCh"); genClear("genNl");   // Einstellungen zu: kein Passphrase-Vorschlag bleibt im DOM stehen
  subAnimStop(); subUnderDrop();   // schließt das Menü ganz (z. B. beim Sperren), bleibt kein Abbild der Übersicht liegen
  setTimeout(checkBack, 0);
  const sh = $("menuSheet");
  if (sh.hidden) { closeSub(); return; }
  // eine offene Rückfrage nach dem Sicherungspasswort gilt nur für diesen Besuch: später festgelegt, startet kein Sichern von selbst
  if (bkPwAsk) { bkPwAsk = false; bkPwEditing = false; try { refreshNoLockUI(); } catch (e) {} }
  if (menuAnim) { menuAnim.cancel(); menuAnim = null; }
  const done = () => { sh.hidden = true; closeSub(); $("menuBtn").focus({ preventScroll: true }); };   // erst nach dem Hinausgleiten zurück zur Übersicht, sonst springt der Inhalt
  if (reducedMotion() || !sh.animate) { done(); return; }
  const from = sh.style.transform || "none", swiped = !!backOut;   // nach dem Zurückwischen aus der Wischlage weiter
  const dir = swiped && backOut.edge ? -1 : 1;   // dieselbe Bewegung wie bei einer Notiz, auch per Pfeil und Zurück-Taste (seit 1.46.1)
  backExitLook(sh, swiped ? (sh.style.borderRadius || "28px") : "", sh.style.boxShadow);
  const a = sh.animate(backExitFrames(from, dir * sh.offsetWidth * 0.62), { duration: BACK_MS, easing: BACK_EASE, fill: "forwards" });
  menuAnim = a;
  a.onfinish = () => { if (menuAnim !== a) return; menuAnim = null; a.cancel(); backExitDone(sh); done(); };
  a.oncancel = () => { if (sh._exiting) backExitDone(sh); };
}

/* Fingerabdruck (nur in der Android-App) */
/* Systemfarben (Material You): Android liefert Farbtöne, daraus werden hier die Rollen gebildet */
const TONES = [0, 10, 50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000];
function mixHex(a, b, t) {
  const x = [1, 3, 5].map(i => parseInt(a.slice(i, i + 2), 16)), y = [1, 3, 5].map(i => parseInt(b.slice(i, i + 2), 16));
  return "#" + x.map((v, i) => Math.round(v * (1 - t) + y[i] * t).toString(16).padStart(2, "0")).join("");
}
function m3Roles(p, dark) {
  const T = (k, tone) => p[k][TONES.indexOf(tone)];
  const r = dark ? {
    "primary": T("a1", 200), "on-primary": T("a1", 800), "primary-container": T("a1", 700), "on-primary-container": T("a1", 100),
    "secondary-container": T("a2", 700), "on-secondary-container": T("a2", 100),
    "surface": T("n1", 900), "on-surface": T("n1", 100), "on-surface-variant": T("n2", 200), "outline": T("n2", 400), "outline-variant": T("n2", 700)
  } : {
    "primary": T("a1", 600), "on-primary": T("a1", 0), "primary-container": T("a1", 100), "on-primary-container": T("a1", 900),
    "secondary-container": T("a2", 100), "on-secondary-container": T("a2", 900),
    "surface": T("n1", 10), "on-surface": T("n1", 900), "on-surface-variant": T("n2", 700), "outline": T("n2", 500), "outline-variant": T("n2", 200)
  };
  r["sc-low"] = mixHex(r.surface, r.primary, 0.04);
  r["sc"] = mixHex(r.surface, r.primary, 0.07);
  r["sc-high"] = mixHex(r.surface, r.primary, 0.11);
  r["inverse-surface"] = r["on-surface"];
  r["inverse-on-surface"] = r.surface;
  return r;
}
function validPalette(p) {
  return !!p && ["a1", "a2", "n1", "n2"].every(k => Array.isArray(p[k]) && p[k].length === TONES.length && p[k].every(c => /^#[0-9a-fA-F]{6}$/.test(c)));
}
/* Darstellung: System / Hell / Dunkel */
let metaColors = { light: "#eef3ef", dark: "#0a241c" };
function themeMode() {
  let m = "system";
  try { const v = localStorage.getItem("chiffre.theme"); if (v === "light" || v === "dark") m = v; } catch (e) {}
  return m;
}
function oledMode() {
  try { return localStorage.getItem("chiffre.oled") === "1"; } catch (e) { return false; }
}
function setOled(on) {
  try { if (on) localStorage.setItem("chiffre.oled", "1"); else localStorage.removeItem("chiffre.oled"); } catch (e) {}
  applyTheme();
  refreshThemeButtons();
}
function applyTheme() {
  const mode = themeMode(), root = document.documentElement;
  if (mode === "system") root.removeAttribute("data-theme"); else root.setAttribute("data-theme", mode);
  const isDark = mode === "system" ? !!(window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches) : mode === "dark";
  const black = isDark && oledMode();
  root.classList.toggle("oled", black);
  const darkCol = black ? "#000000" : metaColors.dark;
  document.querySelectorAll('meta[name="theme-color"]').forEach(m => {
    const dark = mode === "system" ? /dark/.test(m.media) : mode === "dark";
    m.content = dark ? darkCol : metaColors.light;
    if (mode === "system") m.media = dark ? "(prefers-color-scheme: dark)" : "(prefers-color-scheme: light)";
    else m.removeAttribute("media");
  });
  const n = window.ChiffreNative;
  if (n && typeof n.setBars === "function") {
    const own = mode !== "system" || !!palStored() || black; // eigene Farben (Chiffre-Grün, Papier gewählt): Leisten selbst färben
    const col = isDark ? darkCol : metaColors.light;
    try { n.setBars(own ? (isDark ? 2 : 1) : 0, col); } catch (e) {}
    // Die Hülle merkt sich die Farbe und malt damit beim nächsten Start sofort den richtigen Hintergrund
    try { if (typeof n.rememberLook === "function") n.rememberLook(own ? col : "", isDark, mode !== "system"); } catch (e) {}
    // und welcher Startbildschirm (Ring in Grün oder Systemfarbe, echtes Schwarz) beim nächsten Start passt
    try { if (typeof n.splashStyle === "function") n.splashStyle(paletteMode() === "green", black); } catch (e) {}
  }
}
function startMode() {
  let m = "write";
  try { const v = localStorage.getItem("chiffre.start"); if (v === "notes" || v === "focus") m = "notes"; } catch (e) {}   // "focus" aus 1.45.54-Vorversionen gilt als "Notizen"
  return m;
}
function setStart(mode) {
  try { if (mode === "notes") localStorage.setItem("chiffre.start", "notes"); else localStorage.removeItem("chiffre.start"); } catch (e) {}
  refreshThemeButtons();
}
const FS_SCALE = { s: 0.9, m: 1, l: 1.15, xl: 1.3 };
function fsMode() {
  let m = "m";
  try { const v = localStorage.getItem("chiffre.fs"); if (v && FS_SCALE[v]) m = v; } catch (e) {}
  return m;
}
function applyFs() {
  document.documentElement.style.setProperty("--fs", String(FS_SCALE[fsMode()]));
  if (typeof layoutTiles === "function" && document.getElementById("activeList")) layoutTiles();
}
function setFs(mode) {
  if (!FS_SCALE[mode]) mode = "m";
  try { if (mode === "m") localStorage.removeItem("chiffre.fs"); else localStorage.setItem("chiffre.fs", mode); } catch (e) {}
  applyFs();
  refreshThemeButtons();
}
function viewMode() {
  let m = "list";
  try { const v = localStorage.getItem("chiffre.view"); if (v === "tiles" || v === "compact" || v === "focus") m = v; } catch (e) {}
  return m;
}
function tapMode() {
  let m = "edit";
  try { if (localStorage.getItem("chiffre.tap") === "read") m = "read"; } catch (e) {}
  return m;
}
function setTap(mode) {
  try { if (mode === "read") localStorage.setItem("chiffre.tap", "read"); else localStorage.removeItem("chiffre.tap"); } catch (e) {}
  refreshThemeButtons();
}
function setFocusAll(all) {
  if (all === focusAll) return;
  focusAll = all; render(); window.scrollTo(0, 0);
}
function placeFocusThumb() {   // die helle Fläche unter den gewählten Knopf schieben; beim ersten Zeigen ohne Gleiten
  const fb = $("focusBar"), th = fb && fb.querySelector(".focus-thumb"), on = fb && fb.querySelector('.chip[aria-pressed="true"]');
  if (!th || !on || fb.hidden) { if (th) th.classList.add("still"); return; }
  // noch nicht sichtbar (Seite verdeckt, App gerade entsperrt): Breite 0 würde die Markierung verschwinden lassen.
  // Der ResizeObserver ruft erneut auf, sobald die Leiste eine Größe hat.
  if (!on.offsetWidth) { th.classList.add("still"); return; }
  th.style.width = on.offsetWidth + "px";
  th.style.transform = "translateX(" + on.offsetLeft + "px)";
  if (th.classList.contains("still")) requestAnimationFrame(() => requestAnimationFrame(() => th.classList.remove("still")));
}
function setView(mode) {
  try { if (mode === "tiles" || mode === "compact" || mode === "focus") localStorage.setItem("chiffre.view", mode); else localStorage.removeItem("chiffre.view"); } catch (e) {}
  focusAll = false;
  applyView();
  refreshThemeButtons();
  if (key) render();
}
function layoutTiles() {
  // Versetzte Kacheln: jede Karte belegt so viele 2px-Zeilen, wie sie hoch ist (plus 10 px Abstand).
  // Beim Messen schrumpft die Seite kurz. Die Scrollposition wird danach wiederhergestellt, sonst springt die Ansicht nach oben.
  const todo = [];
  ["activeList", "expiredList", "soonList", "remindList"].forEach(id => {
    const ul = $(id);
    const tiles = ul.classList.contains("tiles");
    ul.querySelectorAll(":scope > li").forEach(li => {
      if (!tiles) { if (li.style.gridRowEnd) li.style.gridRowEnd = ""; return; }
      todo.push(li);
    });
  });
  if (!todo.length) return;   // Liste und Kompakt: nichts zu messen, kein erzwungenes Layout (seit 1.45.89)
  const keepY = window.scrollY;
  // erst alle zurücksetzen, dann alle messen, dann alle setzen (ein Layout statt eines pro Karte)
  todo.forEach(li => { li.style.gridRowEnd = "auto"; });
  const spans = todo.map(li => {
    // Läuft gerade eine Höhen-Animation, ist die sichtbare Höhe kleiner als die echte: dann die Inhaltshöhe messen
    const clipped = li.getAnimations && li.getAnimations().some(a => a.effect && a.effect.getKeyframes().some(k => k.height));
    const hgt = clipped ? li.scrollHeight + (li.offsetHeight - li.clientHeight) : li.getBoundingClientRect().height;
    return Math.max(1, Math.ceil((hgt + 10) / 2));
  });
  todo.forEach((li, i) => { li.style.gridRowEnd = "span " + spans[i]; });
  if (window.scrollY !== keepY) window.scrollTo(0, keepY);
}
function applyView() {
  const vm = viewMode();
  ["activeList", "expiredList", "soonList", "remindList"].forEach(id => {
    $(id).classList.toggle("tiles", vm === "tiles");
    $(id).classList.toggle("compact", vm === "compact");
  });
  layoutTiles();
}
let dynAvail = false;   // Android liefert Systemfarben (Material You)
function palStored() { try { const v = localStorage.getItem("chiffre.palette"); return v === "green" || v === "paper" || v === "graphite" ? v : ""; } catch (e) { return ""; } }
function paletteMode() {
  let m = "dynamic";
  try { const v = localStorage.getItem("chiffre.palette"); if (v === "green" || v === "paper" || v === "graphite") m = v; } catch (e) {}
  if (m === "dynamic" && !dynAvail) m = "green";
  return m;
}
function setPalette(mode) {
  try { if (mode === "green" || mode === "paper" || mode === "graphite") localStorage.setItem("chiffre.palette", mode); else localStorage.removeItem("chiffre.palette"); } catch (e) {}
  applySystemColors();
  refreshThemeButtons();
}
function setTheme(mode) {
  try { if (mode === "system") localStorage.removeItem("chiffre.theme"); else localStorage.setItem("chiffre.theme", mode); } catch (e) {}
  applyTheme();
  refreshThemeButtons();
}
function refreshThemeButtons() {
  const mode = themeMode();
  document.querySelectorAll("#themeChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
  const sm = startMode();
  document.querySelectorAll("#startChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.start === sm)));
  const so = sortMode();
  document.querySelectorAll("#sortChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.sort === so)));
  const fm = fsMode();
  document.querySelectorAll("#fsChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.fs === fm)));
  const tm = tapMode();
  document.querySelectorAll("#tapChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.tap === tm)));
  const at = $("advToggle"); if (at) at.checked = advMode(); refreshAdvNote();
  const vm = viewMode();
  document.querySelectorAll("#viewChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.view === vm)));
  if ($("viewNote")) $("viewNote").hidden = vm !== "focus";
  if ($("sortRow")) $("sortRow").hidden = vm === "focus";   // im Fokus bewirkt die Sortierung nichts
  const lp = langPref();
  document.querySelectorAll("#langChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.lang === lp)));
  const pm = paletteMode();
  document.querySelectorAll("#paletteChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.pal === pm)));
  const om = oledMode() ? "1" : "0";
  document.querySelectorAll("#oledChips .chip").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.oled === om)));
  if ($("oledRow")) $("oledRow").hidden = themeMode() === "light";   // wirkt nur im Dunkeln: bei "Hell" nicht zeigen
}

/* Papier: warmer Papierton (hell) und weiches Anthrazit (dunkel), gedämpfte Notizfarben */
const PAPER = {
  light: { "surface": "#f6f1e7", "sc-low": "#fbf7ef", "sc": "#fffcf6", "sc-high": "#ece4d6", "on-surface": "#2f2a23", "on-surface-variant": "#6e655a",
    "primary": "#4a3f30", "on-primary": "#fffcf6", "primary-container": "#e9dfcc", "on-primary-container": "#3a3024", "secondary-container": "#ede5d6", "on-secondary-container": "#2f2a23",
    "outline": "#8c8172", "outline-variant": "#ddd3c2", "inverse-surface": "#2f2a23", "inverse-on-surface": "#f6f1e7", "state": "rgba(74, 63, 48, 0.08)", "warn": "#8a5a10",
    "c-red-bg": "#f3d3cc", "c-red-ac": "#c9776a", "c-orange-bg": "#f5ddbd", "c-orange-ac": "#d29a52", "c-yellow-bg": "#f4e7b0", "c-yellow-ac": "#cdb24a",
    "c-green-bg": "#d3e5c8", "c-green-ac": "#7fa36a", "c-blue-bg": "#d2e0ee", "c-blue-ac": "#6f97bf", "c-violet-bg": "#e0d6ee", "c-violet-ac": "#9a86c2" },
  dark: { "surface": "#24262a", "sc-low": "#292b2f", "sc": "#2e3135", "sc-high": "#383b40", "on-surface": "#e9e4da", "on-surface-variant": "#a8a195",
    "primary": "#e2cfae", "on-primary": "#2a2418", "primary-container": "#4a4232", "on-primary-container": "#f1e4cc", "secondary-container": "#3d3c38", "on-secondary-container": "#e9e4da",
    "outline": "#8e887e", "outline-variant": "#42454a", "inverse-surface": "#e9e4da", "inverse-on-surface": "#24262a", "state": "rgba(255, 255, 255, 0.08)", "warn": "#e2b35f",
    "c-red-ink": "#f3eee6", "c-orange-ink": "#f3eee6", "c-yellow-ink": "#f3eee6", "c-green-ink": "#f3eee6", "c-blue-ink": "#f3eee6", "c-violet-ink": "#f3eee6",
    "c-red-bg": "#6e3d39", "c-red-ac": "#e39a8e", "c-orange-bg": "#74502c", "c-orange-ac": "#e2b07a", "c-yellow-bg": "#6b5c2b", "c-yellow-ac": "#dcc77a",
    "c-green-bg": "#3e5a3e", "c-green-ac": "#a4c690", "c-blue-bg": "#34506e", "c-blue-ac": "#a2c2e2", "c-violet-bg": "#4f4472", "c-violet-ac": "#bfaee2" }
};
/* Graphit (1.45.98): neutrales Anthrazit ohne Farbstich, Akzent Mintgrün; hell ein kühles Grau */
const GRAPHITE = {
  light: { "surface": "#f1f2f3", "sc-low": "#f7f8f8", "sc": "#ffffff", "sc-high": "#e4e6e8", "on-surface": "#1b1e21", "on-surface-variant": "#5b6268",
    "primary": "#1f6b52", "on-primary": "#ffffff", "primary-container": "#cfe8dc", "on-primary-container": "#0b2d22", "secondary-container": "#e4e6e8", "on-secondary-container": "#1b1e21",
    "outline": "#7a8188", "outline-variant": "#d6dadd", "inverse-surface": "#2b2f33", "inverse-on-surface": "#f1f2f3", "state": "rgba(27, 30, 33, 0.08)", "warn": "#8a5a10" },
  dark: { "surface": "#1b1e21", "sc-low": "#202326", "sc": "#25292c", "sc-high": "#2f3337", "on-surface": "#e7e9eb", "on-surface-variant": "#a8aeb3",
    "primary": "#8fd3b6", "on-primary": "#0b3a2c", "primary-container": "#2f4a40", "on-primary-container": "#d4f2e4", "secondary-container": "#30343a", "on-secondary-container": "#e7e9eb",
    "outline": "#8c9298", "outline-variant": "#3a3f44", "inverse-surface": "#e7e9eb", "inverse-on-surface": "#1b1e21", "state": "rgba(255, 255, 255, 0.08)", "warn": "#e2b35f" }
};
const PALS = { paper: PAPER, graphite: GRAPHITE };
function applySystemColors() {
  const n = window.ChiffreNative;
  const css = r => Object.keys(r).map(k => "--" + k + ":" + r[k]).join(";");
  const fresh = () => { $("dynColors").textContent = ""; metaColors = { light: "#eef3ef", dark: "#0a241c" }; applyTheme(); };
  let p = null;
  if (n && typeof n.systemColors === "function") { try { p = JSON.parse(n.systemColors() || "null"); } catch (e) {} }
  dynAvail = validPalette(p);
  const dc = document.querySelector('#paletteChips [data-pal="dynamic"]'); if (dc) dc.hidden = !dynAvail;
  const PL = PALS[paletteMode()];
  if (PL) {
    $("dynColors").textContent = ":root{" + css(PL.light) + "}@media (prefers-color-scheme: dark){:root:not([data-theme=\"light\"]){" + css(PL.dark) + "}}:root[data-theme=\"dark\"]{" + css(PL.dark) + "}";
    metaColors = { light: PL.light.surface, dark: PL.dark.surface };
    applyTheme(); return;
  }
  if (!dynAvail || paletteMode() === "green") { fresh(); return; }
  const light = m3Roles(p, false), dark = m3Roles(p, true);
  $("dynColors").textContent = ":root{" + css(light) + "}@media (prefers-color-scheme: dark){:root:not([data-theme=\"light\"]){" + css(dark) + "}}:root[data-theme=\"dark\"]{" + css(dark) + "}";
  metaColors = { light: light.surface, dark: dark.surface };
  applyTheme();
}

/* Passwort trotz Fingerabdruck: Gedächtnisstütze, damit man das Passwort nicht vergisst */
const PW_CHOICES = [0, 7, 14, 28]; // Tage, 0 = nie
const PW_HINT = "Bitte einmal das Passwort eingeben. Danach geht der Fingerabdruck wieder.";
function pwEveryDays() {
  let d = 28;
  try { const raw = localStorage.getItem("chiffre.pwEvery"); if (raw !== null && PW_CHOICES.includes(Number(raw))) d = Number(raw); } catch (e) {}
  return d;
}
function lastPwAt() {
  try {
    const v = Number(localStorage.getItem("chiffre.lastPw"));
    if (v > 0) return v;
    localStorage.setItem("chiffre.lastPw", String(Date.now())); // erste Messung: ab jetzt zählen
  } catch (e) {}
  return Date.now();
}
function markPw() { try { localStorage.setItem("chiffre.lastPw", String(Date.now())); } catch (e) {} }
function pwDue() {
  const d = pwEveryDays();
  if (d === 0) return false;
  const last = lastPwAt(), now = Date.now();
  if (last > now + 300000) return true; // Uhr zurückgestellt: lieber nach dem Passwort fragen
  return now - last >= d * DAY;
}
function refreshPwNext() {
  const d = pwEveryDays();
  $("pwSel").value = String(d);
  if (d === 0) { $("pwNext").textContent = tr("Chiffre fragt nur nach dem Passwort, wenn du es selbst eintippst."); return; }
  const due = new Date(lastPwAt() + d * DAY).toLocaleDateString(locale(), { day: "2-digit", month: "2-digit", year: "numeric" });
  $("pwNext").textContent = tr("Nächste Passwortabfrage spätestens am {date}.", { date: due });
}
function bioNative() {
  const n = window.ChiffreNative;
  return n && typeof n.biometricStatus === "function" ? n : null;
}
function bioReady() {
  const n = bioNative();
  try { return !!n && n.biometricStatus() === 2 && !!n.biometricEnabled() && !pwDue() && !bioLocked(); } catch (e) { return false; }
}
function bioMsgText(code) {
  if (code === "invalid") return tr("Die Fingerabdrücke auf dem Gerät haben sich geändert. Gib dein Passwort ein und richte den Fingerabdruck neu ein.");
  if (code === "error") return tr("Der Fingerabdruck hat nicht geklappt. Nutze das Passwort.");
  if (code === "lockout") return tr("Der Fingerabdruck ist nach zu vielen Fehlversuchen kurz gesperrt. Nutze das Passwort oder versuche es gleich noch einmal.");
  if (code === "reseal") return tr(PW_HINT);   // Android nimmt den Schlüssel nicht mehr: nach dem Passwort wird er neu eingerichtet
  if (code === "canceled") return tr("Android hat die Abfrage abgebrochen. Versuche es noch einmal oder nutze das Passwort.");   // nicht du: dein Abbrechen bleibt still
  return "";
}
/* Wo der Schlüssel im Android-Keystore liegt (KeyLevel.java). Nur anzeigen, was das Gerät wirklich meldet. */
const KEY_LEVEL_TEXT = {
  strongbox: "Schlüssel geschützt im eigenen Sicherheitschip des Geräts (StrongBox).",
  tee: "Schlüssel geschützt im abgeschirmten Bereich des Prozessors (TEE).",
  secure: "Schlüssel geschützt durch Hardware des Geräts.",
  software: "Achtung: Dieses Gerät schützt den Schlüssel nur per Software, nicht durch Hardware."
};
function keyLevels() {
  const n = window.ChiffreNative, out = {};
  try { if (n && typeof n.keyLevels === "function") for (const part of String(n.keyLevels() || "").split(";")) { const i = part.indexOf(":"); if (i > 0) out[part.slice(0, i)] = part.slice(i + 1); } } catch (e) {}
  return out;
}
function showKeyLevel(el, lvl) {
  if (!el) return;
  const t = KEY_LEVEL_TEXT[lvl];
  el.hidden = !t; el.textContent = t ? tr(t) : "";
  el.classList.toggle("warn", lvl === "software");
}
let keyLvCache = {};   // zuletzt gemeldete Schlüsselorte: die Zeilen in „Sicherheit“ lesen nur hieraus, damit der Keystore nicht öfter gefragt wird
function refreshKeyLevels() {
  const lv = keyLevels(); keyLvCache = lv;
  let bioOn = false; try { const b = bioNative(); bioOn = !!(b && b.biometricEnabled()); } catch (e) {}
  showKeyLevel($("bioLevel"), bioOn ? lv.bio : "");
  showKeyLevel($("nlLevel"), noLock() ? lv.nolock : "");
}
function refreshBio() {
  if (!$("menuSheet").hidden && !keyLevelsLater) { try { refreshKeyLevels(); } catch (e) {} }   // fragt den Keystore: nur bei offenen Einstellungen, nicht beim Start (beim Öffnen des Menüs siehe openMenu)
  const n = bioNative();
  if (!n) return;
  let status = 0, on = false;
  try { status = n.biometricStatus(); on = !!n.biometricEnabled(); } catch (e) {}
  const due = status === 2 && on && pwDue();
  if (!on) { lsDel("chiffre.bioCode"); lsDel("chiffre.bioLocked"); lsDel("chiffre.codeFails"); lsDel("chiffre.duress"); }
  $("bioBtn").hidden = !(status === 2 && on && !!loadVault() && !key && !due && !bioLocked() && !codePending);
  if (due && !key && !!loadVault() && !$("lockMsg").textContent) $("lockMsg").textContent = tr(PW_HINT);
  $("pwWrap").hidden = !(status === 2 && on);
  if (!$("pwWrap").hidden) refreshPwNext();
  $("bioPanel").hidden = status === 0;
  $("bioLead").textContent = status === 1
    ? tr("Richte zuerst in den Android-Einstellungen einen Fingerabdruck ein.")
    : on
      ? tr("Der Fingerabdruck entsperrt Chiffre. Das Passwort funktioniert weiterhin. Ändern sich die Fingerabdrücke auf dem Gerät, wird er automatisch abgeschaltet.")
      : tr("Entsperre Chiffre zusätzlich mit deinem Fingerabdruck. Dafür merkt sich Android dein Passwort, geschützt durch den Fingerabdruck. Ohne Fingerabdruck ist es nicht lesbar.");
  $("bioForm").hidden = status !== 2 || on || bioFolded;
  $("bioStart").hidden = status !== 2 || on || !bioFolded;
  $("bioOff").hidden = status !== 2 || !on;
  refreshCodePanel(status, on);
  try { refreshGroups(); } catch (e) {}
}
/* Code nach Fingerabdruck: Das gemerkte Passwort wird zusätzlich mit einem Zahlencode (PBKDF2 + AES-GCM) umhüllt.
   Android gibt nach dem Fingerabdruck nur diese Hülle heraus. Ohne den Code bleibt sie unlesbar. */
const CODE_PREFIX = "CC1.", CODE_AAD = enc.encode("chiffre-bio-code-v1"), CODE_MAX_FAILS = 5;
let codePending = null, bioPendingKind = "";
// Nach dem Ausschalten bleibt das Einrichten eingeklappt, damit man das Passwortfeld nicht für eine Bestätigung hält
let bioFolded = true;   // 1.45.98: das Passwortfeld erscheint erst nach dem Schalter
function codeValid(c) { return /^[0-9]{4,8}$/.test(c); }
function codeTooSimple(c) {
  if (/^(\d)\1+$/.test(c)) return true;
  let up = true, down = true;
  for (let i = 1; i < c.length; i++) { const d = c.charCodeAt(i) - c.charCodeAt(i - 1); if (d !== 1) up = false; if (d !== -1) down = false; }
  return up || down;
}
function bioCodeOn() { return lsGet("chiffre.bioCode") === "1"; }
function bioLocked() { return lsGet("chiffre.bioLocked") === "1"; }
async function codeWrap(pw, code) {
  const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const k = await deriveKey(code, salt, ITER);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: CODE_AAD }, k, enc.encode(pw)));
  return CODE_PREFIX + b64(salt) + "." + b64(iv) + "." + b64(ct);
}
async function codeUnwrap(blob, code) {
  try {
    const parts = String(blob).slice(CODE_PREFIX.length).split(".");
    if (parts.length !== 3) return null;
    const k = await deriveKey(code, ub64(parts[0]), ITER);
    const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: ub64(parts[1]), additionalData: CODE_AAD }, k, ub64(parts[2]));
    return new TextDecoder().decode(pt);
  } catch (e) { return null; }
}
async function checkPassword(pw) {
  const vault = loadVault(); if (!vault) return false;
  try { return !!await unsealPw(pw, vault); } catch (e) { return false; }
}
/* Code-Tastenfeld (seit 1.47.0): Den Code nach dem Fingerabdruck tippt man auf eigenen Tasten, nie auf der Tastatur von Android
   (kein Weg über eine Tastatur-App); Prüfung und Ablauf des Codes bleiben gleich. Ungemischt liegen die Ziffern wie beim Telefon.
   Gemischt (Schalter unter Sicherheit > Code nach Fingerabdruck, Standard aus): Es gibt Angriffe, die eine PIN allein aus Lage und
   Bewegung der Hand auf Video erschließen, auch wenn das Tastenfeld nicht zu sehen ist. Liegen die Ziffern jedes Mal anders, verrät
   die Bewegung nichts. Gemischt wird mit Fisher-Yates und crypto.getRandomValues, mit Verwerfen statt Modulo (keine Verzerrung),
   beim Öffnen und nach jedem falschen Code. */
function codeScrOn() { return lsGet("chiffre.codeScramble") === "1"; }
function codeVibOn() { return lsGet("chiffre.codeVib") !== "0"; }   // Vibration beim Tippen, Standard an
function rndBelow(n) {   // gleichverteilt in 0..n-1: Werte über dem größten Vielfachen von n werden verworfen
  const lim = 256 - 256 % n, b = new Uint8Array(1);
  for (;;) { crypto.getRandomValues(b); if (b[0] < lim) return b[0] % n; }
}
function shuffleDigits() {
  const d = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9];
  for (let i = d.length - 1; i > 0; i--) { const j = rndBelow(i + 1), t = d[i]; d[i] = d[j]; d[j] = t; }
  return d;
}
const PAD_FIXED = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0];   // ungemischt wie beim Telefon: 1 2 3 oben, 0 unten in der Mitte
function codePadShuffle() {
  const pad = $("codePad"); if (!pad || pad.hidden) return;
  const order = codeScrOn() ? shuffleDigits() : PAD_FIXED, keys = pad.querySelectorAll("button[data-digit]");
  keys.forEach((b, i) => { const v = String(order[i]); b.dataset.digit = v; b.textContent = v; b.setAttribute("aria-label", v); });
}
function codePadPrepare() {
  const pad = $("codePad"), inp = $("codeIn");
  if (!pad.childElementCount) {
    const key = i => h("button", { type: "button", "data-digit": String(i), "aria-label": String(i) }, String(i));
    const del = h("button", { type: "button", class: "del", "aria-label": tr("Löschen") }, tr("Löschen"));
    // OK unten rechts (fest wie Löschen unten links); es löst dasselbe aus wie „Entsperren“, das dann verborgen ist
    const ok = h("button", { type: "button", class: "ok", "aria-label": tr("Entsperren") }, "OK");
    pad.append(...[0, 1, 2, 3, 4, 5, 6, 7, 8].map(key), del, key(9), ok);
    pad.setAttribute("aria-label", tr("Zifferntasten"));
    new MutationObserver(() => { const busy = $("codeOk").disabled; ok.disabled = busy; ok.textContent = busy ? "…" : "OK"; })
      .observe($("codeOk"), { attributes: true, attributeFilter: ["disabled"] });
    pad.addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b || $("codeOk").disabled) return;   // während der Prüfung nimmt das Feld nichts an
      if (codeVibOn()) haptic("key");   // für jede Taste derselbe Tastenanschlag
      if (b.classList.contains("ok")) { $("codeBox").requestSubmit(); return; }
      if (b.classList.contains("del")) inp.value = inp.value.slice(0, -1);
      else if (inp.value.length < 8) inp.value += b.dataset.digit;
      $("codeMsg").textContent = "";
    });
    // Eine angeschlossene Tastatur tippt weiter direkt: Ziffern, Rücktaste, Eingabe
    document.addEventListener("keydown", e => {
      if ($("codeBox").hidden || $("lockView").hidden || e.ctrlKey || e.metaKey || e.altKey || $("codeOk").disabled) return;
      const t = document.activeElement; if (t && t !== inp && /^(INPUT|TEXTAREA)$/.test(t.tagName)) return;
      if (e.key === "Enter" && t && t.tagName === "BUTTON" && !pad.contains(t)) return;   // Eingabe auf „Passwort nutzen“ bleibt dieser Knopf
      if (/^[0-9]$/.test(e.key)) { if (inp.value.length < 8) inp.value += e.key; $("codeMsg").textContent = ""; e.preventDefault(); }
      else if (e.key === "Backspace") { inp.value = inp.value.slice(0, -1); e.preventDefault(); }
      else if (e.key === "Enter") { $("codeBox").requestSubmit(); e.preventDefault(); }
    });
    // Eine Meldung steht dort, wo der Hinweis steht (gleicher Platz, nichts rückt); für Vorlesehilfen bleibt sie im Meldungsfeld
    new MutationObserver(() => {
      const m = $("codeMsg").textContent, ll = $("lockLead");
      if ($("codeBox").hidden) return;
      ll.textContent = m || tr("Fingerabdruck erkannt. Gib deinen Code ein."); ll.classList.toggle("err", !!m);
    }).observe($("codeMsg"), { childList: true, characterData: true, subtree: true });
  }
  // Seit 1.47.0 immer eigene Tasten statt der Tastatur von Android: der Code läuft nie über eine Tastatur-App, nichts fährt hoch
  // oder schiebt. Der Schalter entscheidet nur, ob gemischt wird.
  pad.hidden = false;
  $("lockView").classList.add("pad-on");   // kompakt, damit alles ohne Verschieben auf den Bildschirm passt
  inp.readOnly = true;
  inp.setAttribute("inputmode", "none");
  codePadShuffle();
}
/* Wechsel zwischen Passwort- und Codefeld (seit 1.47.0): erst alles umstellen (sofort, Prüfungen und Abläufe bleiben gleich),
   dann gleiten Titel und Hinweis von ihrem alten Platz an den neuen, und das neue Feld blendet weich ein. Vorher sprang alles. */
function lockSwap(change, inEl) {
  const anim = !reducedMotion() && !document.hidden && !$("lockView").hidden && !!$("lockView").animate;
  // was oben und unten stehen bleibt, gleitet an seinen neuen Platz (Titel, Hinweis, die Zeile mit „Tresor löschen“)
  const keep = anim ? [$("lockTitle"), $("lockLead"), $("resetBtn").parentElement].filter(e => e && e.offsetParent).map(e => [e, e.getBoundingClientRect().top]) : [];
  change();
  if (!anim) return;
  for (const [el, top] of keep) {
    if (el.hidden || !el.offsetParent) continue;
    const dy = top - el.getBoundingClientRect().top;
    if (Math.abs(dy) > 1) el.animate([{ transform: "translateY(" + dy + "px)" }, { transform: "none" }], { duration: 320, easing: EASE });
  }
  const ll = $("lockLead");
  ll.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, delay: 60, easing: "linear", fill: "backwards" });
  if (inEl && !inEl.hidden) inEl.animate([{ opacity: 0, transform: "translateY(14px)" }, { opacity: 1, transform: "none" }], { duration: 320, delay: 40, easing: EASE, fill: "backwards" });
}
function showCodeBox(blob) {
  codePending = blob;
  $("lockMsg").textContent = ""; $("codeMsg").textContent = ""; $("codeIn").value = "";
  // Der Hinweis ersetzt den Text oben, statt eine Zeile über dem Feld einzufügen. Die Höhe bleibt, so liegt das
  // Codefeld genau dort, wo eben das Passwortfeld war (kein Springen beim Entsperren).
  const ll = $("lockLead");
  if (!ll.dataset.prev) { ll.style.minHeight = ll.getBoundingClientRect().height + "px"; ll.dataset.prev = ll.textContent || " "; }
  // Die Karte behält ihre Größe (mit eigenem Tastenfeld wäre sie sonst etwas kleiner und der Rahmen spränge), solange alles ohne Verschieben passt
  const lv = $("lockView");
  if (!lv.dataset.h && !lv.hidden) { lv.dataset.h = "1"; lv.style.minHeight = lv.getBoundingClientRect().height + "px"; }
  lockSwap(() => {
    ll.textContent = tr("Fingerabdruck erkannt. Gib deinen Code ein.");
    $("bioBtn").hidden = true; $("lockForm").hidden = true; $("codeBox").hidden = false;
    codePadPrepare();
    const over = document.scrollingElement.scrollHeight - innerHeight;
    if (over > 0 && lv.style.minHeight) lv.style.minHeight = Math.max(0, parseFloat(lv.style.minHeight) - over) + "px";
  }, $("codeBox"));

}
function restoreLockLead() {
  const ll = $("lockLead");
  if (ll.dataset.prev) { ll.textContent = ll.dataset.prev.trim(); delete ll.dataset.prev; ll.style.minHeight = ""; }
}
function codeLayoutReset() { const lv = $("lockView"); lv.classList.remove("pad-on"); $("lockLead").classList.remove("err"); lv.style.minHeight = ""; delete lv.dataset.h; }
function hideCodeBox() {
  codeLayoutReset();
  codePending = null; $("codeIn").value = ""; $("codeMsg").textContent = ""; $("codeBox").hidden = true; $("lockForm").hidden = false;
  restoreLockLead();
  refreshBio();
}
async function onCodeSubmit(e) {
  e.preventDefault();
  const blob = codePending; if (!blob) return;
  const code = $("codeIn").value.trim(), btn = $("codeOk"), msg = $("codeMsg"), label = btn.textContent;
  msg.textContent = ""; btn.disabled = true; btn.textContent = tr("Einen Moment …");
  try {
    let pw = null;
    if (codeValid(code)) {
      const hit = duressOn() ? await duressMatch(code) : false;   // beide Prüfungen laufen immer, die Dauer verrät nichts
      pw = await codeUnwrap(blob, code);
      if (hit) { duressWipe(); return; }
    }
    if (pw === null) {
      const n = lsNum("chiffre.codeFails") + 1;
      lsSet("chiffre.codeFails", n); haptic("reject"); lockShake();
      $("codeIn").value = "";
      codePadShuffle();   // gemischt: sofort neu, noch bevor das Feld wieder etwas annimmt
      if (n >= CODE_MAX_FAILS) {
        lsSet("chiffre.bioLocked", "1");
        hideCodeBox();
        $("lockMsg").textContent = tr("Zu viele falsche Codes. Nutze dein Passwort.");
        return;
      }
      const left = CODE_MAX_FAILS - n;
      msg.textContent = left === 1 ? tr("Falscher Code. Noch 1 Versuch.") : tr("Falscher Code. Noch {n} Versuche.", { n: left });
      return;
    }
    let ok = false;
    try { ok = await unlockWithPassword(pw); }
    catch (err) { diag("code-entsperren-fehler", String(err && err.message || err).slice(0, 30)); msg.textContent = tr("Das hat gerade nicht geklappt. Versuche es noch einmal oder gib dein Passwort ein."); return; }   // Fingerabdruck bleibt eingeschaltet
    if (ok) { lsDel("chiffre.codeFails"); codePending = null; $("codeBox").hidden = true; codeLayoutReset(); restoreLockLead(); $("codeIn").value = ""; return; }
    try { window.ChiffreNative.disableBiometric(); } catch (err) {}
    hideCodeBox();
    $("lockMsg").textContent = tr("Das gemerkte Passwort passt nicht mehr. Gib dein Passwort ein.");
  } finally { btn.disabled = false; btn.textContent = label; }
}
function codeFieldsClear() { ["codePw", "codeNew", "codeNew2"].forEach(id => { $(id).value = ""; }); }
async function onCodeSetup(e) {
  e.preventDefault();
  if (!advMode()) return;   // in Einfach gibt es nur „Code ausschalten“, Enter im Passwortfeld richtet nichts ein
  const n = bioNative(); if (!n) return;
  const pw = $("codePw").value, c1 = $("codeNew").value.trim(), c2 = $("codeNew2").value.trim(), msg = $("codeSetMsg"), btn = $("codeGo");
  msg.textContent = "";
  if (!pw) { msg.textContent = tr("Bitte das Passwort eingeben."); return; }
  if (!codeValid(c1)) { msg.textContent = tr("Der Code besteht aus 4 bis 8 Ziffern."); return; }
  if (c1 !== c2) { msg.textContent = tr("Die Codes stimmen nicht überein."); return; }
  if (codeTooSimple(c1)) { msg.textContent = tr("Dieser Code ist zu einfach. Wähle keine Folge wie 1234 oder 1111."); return; }
  btn.disabled = true;
  try {
    if (!(await checkPassword(pw))) { msg.textContent = tr("Falsches Passwort."); return; }
    markPw();
    const wrapped = await codeWrap(pw, c1);
    bioPendingKind = "code";
    n.enableBiometric(wrapped);
  } catch (err) { msg.textContent = tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; }
}
async function onCodeOff() {
  const n = bioNative(); if (!n) return;
  const pw = $("codePw").value, msg = $("codeSetMsg");
  msg.textContent = "";
  if (!pw) { msg.textContent = tr("Bitte das Passwort eingeben."); return; }
  try {
    if (!(await checkPassword(pw))) { msg.textContent = tr("Falsches Passwort."); return; }
    markPw();
    bioPendingKind = "nocode";
    n.enableBiometric(pw);
  } catch (err) { msg.textContent = tr("Das hat nicht geklappt."); }
}
/* Zerstörungscode: ein zweiter Code, der beim Eingeben alles löscht. Gespeichert wird nur ein gesalzener Hash. */
let dzPending = null;
function codeDist(a, b) { let d = 0; for (let i = 0; i < Math.max(a.length, b.length); i++) if (a[i] !== b[i]) d++; return d; }
async function duressHash(code, salt) {
  const base = await crypto.subtle.importKey("raw", enc.encode("duress:" + code), "PBKDF2", false, ["deriveBits"]);
  return b64(new Uint8Array(await crypto.subtle.deriveBits({ name: "PBKDF2", salt, iterations: ITER, hash: "SHA-256" }, base, 256)));
}
function duressOn() { return !!lsGet("chiffre.duress"); }
async function duressMatch(code) {
  let d = null; try { d = JSON.parse(lsGet("chiffre.duress") || "null"); } catch (e) {}
  if (!d || !d.s || !d.h) return false;
  return (await duressHash(code, ub64(d.s))) === d.h;
}
function duressWipe() {
  const n = window.ChiffreNative;
  wipeVault();
  try { Object.keys(localStorage).filter(k => k.indexOf("chiffre.") === 0).forEach(k => localStorage.removeItem(k)); } catch (e) {}
  try { if (window.indexedDB) indexedDB.deleteDatabase("chiffre-img"); } catch (e) {}
  try { if (n && typeof n.disableBiometric === "function") n.disableBiometric(); } catch (e) {}
  codePending = null; dzPending = null;
  showLock();
  try { if (n && typeof n.wipeAppData === "function") n.wipeAppData(); } catch (e) {}   // Stufe 2: Android löscht die App-Daten, die App beendet sich
}
function dzFieldsClear() { ["dzPw", "dzCur", "dz1", "dz2"].forEach(id => { $(id).value = ""; }); $("dzAck").checked = false; }
async function onDuressSetup(e) {
  e.preventDefault();
  const n = bioNative(); if (!n) return;
  const pw = $("dzPw").value, cur = $("dzCur").value.trim(), c1 = $("dz1").value.trim(), c2 = $("dz2").value.trim(), msg = $("dzMsg"), btn = $("dzGo");
  msg.textContent = "";
  if (!pw) { msg.textContent = tr("Bitte das Passwort eingeben."); return; }
  if (!codeValid(cur)) { msg.textContent = tr("Bitte den aktuellen Code eingeben."); return; }
  if (!codeValid(c1)) { msg.textContent = tr("Der Code besteht aus 4 bis 8 Ziffern."); return; }
  if (c1 !== c2) { msg.textContent = tr("Die Codes stimmen nicht überein."); return; }
  if (codeTooSimple(c1)) { msg.textContent = tr("Dieser Code ist zu einfach. Wähle keine Folge wie 1234 oder 1111."); return; }
  if (c1 === pw) { msg.textContent = tr("Der Zerstörungscode darf nicht dein Passwort sein."); return; }
  if (codeDist(c1, cur) < 3) { msg.textContent = tr("Der Zerstörungscode muss sich in mindestens 3 Stellen vom Code unterscheiden."); return; }
  if (!$("dzAck").checked) { msg.textContent = tr("Bitte bestätige, dass du die Hinweise gelesen hast."); return; }
  btn.disabled = true;
  try {
    if (!(await checkPassword(pw))) { msg.textContent = tr("Falsches Passwort."); return; }
    markPw();
    dzPending = { cur, dz: c1 };
    msg.textContent = tr("Lege den Finger auf, damit Chiffre den aktuellen Code prüfen kann.");
    n.unlockBiometric();
  } catch (err) { dzPending = null; msg.textContent = tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; }
}
async function duressFinish(p, b64s) {
  const msg = $("dzMsg");
  let blob = "";
  try { blob = new TextDecoder().decode(Uint8Array.from(atob(b64s), c => c.charCodeAt(0))); } catch (e) {}
  if (!blob.startsWith(CODE_PREFIX)) { msg.textContent = tr("Der Code nach Fingerabdruck ist nicht eingerichtet."); return; }
  const real = await codeUnwrap(blob, p.cur);
  if (real === null) { msg.textContent = tr("Der aktuelle Code ist falsch."); return; }
  if (codeDist(p.dz, p.cur) < 3) { msg.textContent = tr("Der Zerstörungscode muss sich in mindestens 3 Stellen vom Code unterscheiden."); return; }
  const salt = crypto.getRandomValues(new Uint8Array(16));
  lsSet("chiffre.duress", JSON.stringify({ s: b64(salt), h: await duressHash(p.dz, salt) }));
  dzFieldsClear(); msg.textContent = "";
  refreshBio();
  toast("Zerstörungscode ist eingerichtet");
}
async function onDuressOff() {
  const pw = $("dzPw").value, msg = $("dzMsg");
  msg.textContent = "";
  if (!pw) { msg.textContent = tr("Bitte das Passwort eingeben."); return; }
  if (!(await checkPassword(pw))) { msg.textContent = tr("Falsches Passwort."); return; }
  lsDel("chiffre.duress"); dzFieldsClear(); refreshBio();
  toast("Zerstörungscode ist ausgeschaltet");
}
function refreshCodePanel(status, on) {
  // Einrichten nur in Erweitert. Ist der Code schon an, bleibt er in Einfach sichtbar, damit man ihn ausschalten kann
  const adv = advMode(), active = status === 2 && on && bioCodeOn();
  const show = status === 2 && on && (adv || active);
  $("codePanel").hidden = !show;
  if (!show) { $("dzWrap").hidden = true; return; }
  $("codeLead").textContent = active
    ? tr("Aktiv. Nach dem Fingerabdruck fragt Chiffre deinen Code, auch in Einfach. Nach 5 falschen Codes öffnet nur noch das Passwort.")
    : tr("Nach dem Fingerabdruck fragt Chiffre zusätzlich einen Zahlencode. Ohne den Code bleibt der Fingerabdruck wertlos. Das Passwort öffnet immer.");
  $("codeGo").textContent = active ? tr("Code ändern") : tr("Code einrichten");
  $("codeOff").hidden = !active;
  $("dzWrap").hidden = !active || !adv;   // Zerstörungscode nur in Erweitert (in Einfach steht ein Hinweis, wenn er an ist)
  $("codeScrWrap").hidden = !active; $("codeScr").checked = codeScrOn(); $("codeVib").checked = codeVibOn();
  const dz = duressOn();
  $("dzLead").textContent = dz
    ? tr("Aktiv. Gibst du ihn im Codefeld oder im Passwortfeld ein, löscht Chiffre alles ohne Rückfrage. Er wird ausgeschaltet, sobald du den Code änderst oder ausschaltest.")
    : tr("Ein zweiter Code, der den Tresor sofort löscht. Wähle ihn so, dass du ihn nicht mit deinem echten Code verwechselst.");
  $("dzGo").textContent = dz ? tr("Zerstörungscode ändern") : tr("Zerstörungscode einrichten");
  $("dzOff").hidden = !dz;
}
/* Android ließ den Fingerabdruck-Schlüssel nicht mehr zu, obwohl das Gerät entsperrt war ("reseal"). Nach der
   Passworteingabe wird der Fingerabdruck neu eingerichtet, genau wie von Hand: eine Abfrage, gleiche Einstellungen.
   Mit Code nach dem Fingerabdruck geht das nicht von selbst, weil der Code fehlt: dann nur ein Hinweis. */
function bioReseal(pw) {
  lsDel("chiffre.bioReseal");
  const n = bioNative();
  try { if (!n || !n.biometricEnabled()) return; } catch (e) { return; }
  if (lsGet("chiffre.bioCode")) { toast("Richte den Fingerabdruck unter Einstellungen > Sicherheit neu ein.", 5000); return; }
  bioPendingKind = "plain";
  try { n.enableBiometric(pw); } catch (e) { bioPendingKind = ""; }
}
/* Automatische Fingerabdruck-Abfrage beim Öffnen und Zurückkehren. In der App startet die Hülle sie erst, wenn Chiffre
   wirklich vorne ist (vorher lehnte Android das Fenster ab oder antwortete gar nicht, und der Knopf blieb danach stumm).
   Dann fragt sie über chiffreBioWanted nach, ob es noch nötig ist. */
function bioAuto() {
  if (key || !bioReady()) return;
  const n = window.ChiffreNative;
  try { if (typeof n.unlockBiometricAuto === "function") n.unlockBiometricAuto(); else n.unlockBiometric(); } catch (e) {}
}
function bioWanted() { return !key && !!loadVault() && bioReady() && !codePending && !dzPending; }
async function unlockWithPassword(pw) {   // false = Passwort passt nicht; technische Fehler werden geworfen
  lockAnim(true);
  try { return await unlockWithPasswordNow(pw); } finally { lockAnim(false); }
}
async function unlockWithPasswordNow(pw) {
  const vault = loadVault(), gen = lockGen;
  if (!vault) return false;
  const r = await unsealPw(pw, vault);
  if (!r) return false;
  key = r.k; meta = metaOf(vault); notes = cleanNotes(r.data);
  const mig = await migrateKdf(r.pw);
  await lockFinish();
  if (gen !== lockGen) { lock(); return true; }   // Passwort stimmte, aber inzwischen gesperrt: nicht öffnen
  enterApp();
  if (mig) toast(mig);
  return true;
}
async function onBioEnable(e) {
  e.preventDefault();
  const n = bioNative(); if (!n) return;
  const pw = $("bioPw").value, btn = $("bioOn"), msg = $("bioMsg");
  msg.textContent = "";
  if (!pw) { msg.textContent = tr("Bitte das Passwort eingeben."); return; }
  btn.disabled = true;
  try {
    const vault = loadVault();
    const r = await unsealPw(pw, vault);
    if (!r) { msg.textContent = tr("Falsches Passwort."); return; }
    markPw();
    bioPendingKind = "plain";
    n.enableBiometric(r.pw);   // die Schreibweise, die wirklich passt
  } catch (err) { msg.textContent = tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; }
}
/* Alles unter einem neuen Schlüssel neu verschlüsseln (Passwortwechsel, Umstellung auf Argon2id). Der alte Tresor bleibt gültig, bis der neue vollständig gespeichert ist.
   Lässt sich ein vorhandenes Bild nicht lesen, bricht der ganze Wechsel ab, auch nach mehreren schon umgeschlüsselten Bildern (seit 1.45.85):
   Der Tresor wird dann nicht geschrieben, die neuen Bild-Einträge werden entfernt, das alte Passwort gilt weiter. Vorher galt ein Lesefehler
   als „Bild gibt es nicht“; das Bild blieb unter dem alten Schlüssel liegen und war nach dem Wechsel verloren. Nur ein Eintrag, den es
   wirklich nicht (mehr) gibt, wird übersprungen. Die Fehlerarten werden getrennt gemeldet: Liefert der Speicher den Eintrag nicht
   (vorübergehend), heißt es „gleich noch einmal versuchen“. Ist der Eintrag unvollständig oder stimmt seine Prüfsumme nicht
   (beschädigt, hilft kein neuer Versuch), nennt Chiffre die Notiz, aus der das Bild entfernt werden muss. */
const REKEY_IMG_ERR = "Ein Bild ließ sich nicht lesen. Es wurde nichts geändert, bitte versuche es gleich noch einmal.";
const REKEY_IMG_BAD = "Ein Bild in der Notiz „{name}“ ist beschädigt und lässt sich nicht öffnen. Es wurde nichts geändert. Entferne das Bild aus der Notiz und versuche es dann noch einmal.";
async function rekey(oldKey, newKey, newMeta, vault, startKey, startNotes) {
  const idMap = new Map(), made = [];
  imgBusy++;
  try {
    // 1. Bilder unter neuen Kennungen neu verschlüsseln. Die alten Einträge bleiben unberührt.
    if (imgAvailable()) {
      for (const n of startNotes) for (const id of (n.img || [])) {
        if (idMap.has(id)) continue;
        let rec, tb, fb;
        try { rec = await imgGet(id); } catch (e) { throw new Error(tr(REKEY_IMG_ERR)); }   // Speicherfehler: vorübergehend
        if (rec === undefined || rec === null) { idMap.set(id, id); continue; }   // gibt es wirklich nicht (mehr): nichts, was verloren gehen könnte
        const bad = () => new Error(tr(REKEY_IMG_BAD, { name: noteLabel(n) }));
        if (!imgRecOk(rec)) throw bad();   // unvollständig: Vorschau oder großes Bild fehlt
        try { tb = await openImg(oldKey, id, "t", rec.t); fb = await openImg(oldKey, id, "f", rec.f); }
        catch (e) { throw e && e.name === "OperationError" ? bad() : new Error(tr("Das hat nicht geklappt.")); }   // Prüfsumme stimmt nicht: beschädigt
        const nid = uid();
        await imgPut({ id: nid, t: await sealImg(newKey, nid, "t", tb), f: await sealImg(newKey, nid, "f", fb) });
        made.push(nid); idMap.set(id, nid);
      }
    }
    const newNotes = startNotes.map(n => (n.img && n.img.length) ? Object.assign({}, n, { img: n.img.map(id => idMap.get(id) || id) }, n.pdf ? { pdf: n.pdf.map(g => g.map(id => idMap.get(id) || id)) } : {}) : n);
    const sealed = await seal(newKey, newNotes, newMeta);
    try { if (cleanNotes(await unseal(newKey, sealed)).length !== newNotes.length) throw new Error("check"); } catch (e) { throw new Error(tr("Das hat nicht geklappt.")); }
    // 2. Erst jetzt den neuen Tresor schreiben (ein einziger Schreibvorgang). Vorher laufende Speichervorgänge abwarten. Wurde inzwischen gesperrt oder gelöscht, nichts schreiben.
    await persistTail;
    if (key !== startKey || notes !== startNotes) throw new Error(tr("Das hat nicht geklappt. Bitte erneut versuchen."));
    const hadStore = storageOk;
    saveVault(sealed);
    if (hadStore && !storageOk) { saveVault(vault); storageOk = hadStore; throw new Error(tr("Speichern fehlgeschlagen.")); }
    key = newKey; meta = newMeta; notes = newNotes;
    saveCustomColors().catch(() => {});
    await rekeyDrafts(oldKey, newKey);   // Entwürfe ebenso
    // 3. Alte Bilder entfernen. Bleibt etwas liegen, räumt die Müllsammlung es später auf.
    for (const [oldId, nid] of idMap) if (oldId !== nid) { try { await imgDel(oldId); } catch (e) {} }
  } catch (err) {
    for (const nid of made) { try { await imgDel(nid); } catch (e) {} }
    throw err;
  } finally { imgBusy--; }
}
/* Passwort ändern: neuer Salt, neuer Schlüssel, alles neu verschlüsselt. */
async function changePassword(oldPw, newPw) {
  const vault = loadVault();
  if (!key || !vault) throw new Error(tr("Das hat nicht geklappt."));
  const startKey = key, startNotes = notes;
  const ro = await unsealPw(oldPw, vault);
  if (!ro) throw new Error(tr("Das aktuelle Passwort ist falsch."));
  const oldKey = ro.k;
  const newMeta = await freshMeta();
  const newKey = await keyFor(newPw, newMeta);
  await rekey(oldKey, newKey, newMeta, vault, startKey, startNotes);
  clearImgCache();
  markPw(); lsDel("chiffre.fails"); resetBackupBase();
  let bioWasOn = false;
  try { const n = bioNative(); if (n && n.biometricEnabled()) { bioWasOn = true; n.disableBiometric(); } } catch (e) {}
  scheduleGc();
  return { bioWasOn };
}
/* Umstellung eines älteren Tresors (PBKDF2, v1) auf Argon2id und Anhebung schwächerer Argon2id-Einstellungen. Läuft beim Entsperren mit dem Passwort, bevor die App erscheint. Schlägt etwas fehl, bleibt der alte Tresor unverändert und es wird beim nächsten Entsperren erneut versucht. */
function kdfUpgradeKind(v) {   // "" = nichts zu tun, sonst der Hinweistext
  if (!v) return "";
  if (v.v === 1) return "Tresor auf Argon2id umgestellt";
  if (v.v === 2 && (v.m < A2.m || v.t < A2.t)) return "Schlüsselableitung verstärkt";   // nie schwächer machen: stärkere Tresore bleiben, wie sie sind
  return "";
}
async function migrateKdf(pw) {
  const vault = loadVault();
  const kind = kdfUpgradeKind(vault);
  if (!key || !kind) return false;
  try {
    if (!await argonReady()) return false;
    const startKey = key, startNotes = notes, oldKey = key;
    const newMeta = await freshMeta();
    if (newMeta.v !== 2) return false;
    const newKey = await keyFor(pw, newMeta);
    await rekey(oldKey, newKey, newMeta, vault, startKey, startNotes);
    clearImgCache(); resetBackupBase(); scheduleGc();
    diag("kdf", "argon2id " + newMeta.t);
    return kind;
  } catch (e) { diag("kdf-umstellung-fehlgeschlagen", String(e && e.message || e).slice(0, 40)); return false; }
}
let bkPwAsk = false;   // Einfach: das Sicherungspasswort wird erst beim Sichern erfragt
let bkPwEditing = false;   // „Sicherungspasswort ändern“ wurde bewusst geöffnet
function refreshNoLockUI() {
  const nl = noLock(), n = nlNative();
  document.body.classList.toggle("nolock", nl);
  const on = $("nlOnPanel"); if (on) on.hidden = nl || !n;   // auch in Einfach: die bequeme Variante für alle, die keine Sperre wollen
  const box = $("bkPwBox");
  if (box) {
    const has = nl && !!nlBackupPw();
    // Einfach: ohne Passwort erst, wenn es beim Sichern fehlt; mit Passwort nur der Knopf zum Ändern
    box.hidden = !nl || (!advMode() && !bkPwAsk && !has);
    $("bkPwState").hidden = has && !advMode();
    if (!has) bkPwEditing = false;
    $("bkPw1Lbl").textContent = tr(has ? "Neues Sicherungspasswort" : "Sicherungspasswort");
    $("bkPw2Lbl").textContent = tr(has ? "Neues Sicherungspasswort wiederholen" : "Sicherungspasswort wiederholen");
    $("bkPwGo").textContent = tr(has ? "Sicherungspasswort ändern" : "Sicherungspasswort festlegen");
    $("bkPwCancel").hidden = !has;
    if (has) $("bkPwForm").hidden = !bkPwEditing;   // bleibt zu, bis man es bewusst öffnet
    $("bkPwState").textContent = has ? tr("Sicherungspasswort ist festgelegt. Damit öffnest du die Sicherung auch auf einem anderen Gerät.") : tr("Sicherungen brauchen ein eigenes Passwort, damit du sie auf einem anderen Gerät öffnen kannst. Lege es jetzt fest.");
    $("bkPwEdit").hidden = !has || !$("bkPwForm").hidden;
    if (!has) $("bkPwForm").hidden = false;
  }
  const short = $("bkShort");
  if (short) short.textContent = !nl ? tr("Die Sicherung ist verschlüsselt. Zum Wiederherstellen brauchst du dein Passwort.")
    : nlBackupPw() ? tr("Die Sicherung ist mit deinem Sicherungspasswort verschlüsselt. Du brauchst es zum Wiederherstellen.")
    : tr("Beim ersten Sichern legst du ein Sicherungspasswort fest. Damit wird die Sicherung verschlüsselt, und du brauchst es zum Wiederherstellen.");
  const lead = $("bkLead");
  if (lead) lead.textContent = nl
    ? tr("Die Sicherung ist mit deinem Sicherungspasswort verschlüsselt und nur damit lesbar. Sie enthält die Notizen zum Zeitpunkt des Exports, auch wenn sie später ablaufen. Lösche alte Sicherungen, wenn sie nicht mehr gebraucht werden.")
    : tr("Die Sicherung ist so verschlüsselt wie dein Tresor und nur mit deinem Passwort lesbar. Sie enthält die Notizen zum Zeitpunkt des Exports, auch wenn sie später ablaufen. Lösche alte Sicherungen, wenn sie nicht mehr gebraucht werden. Sicherungen aus früheren Versionen sind schwächer geschützt (PBKDF2). Ersetze sie durch neue.");
  const sum = $("sumSec"); if (sum && nl) sum.textContent = tr("Ohne Passwort");
}
async function onNlPwSet(e) {   // ohne Passwort -> mit Passwort
  e.preventDefault();
  const n = nlNative(), msg = $("nlPwMsg"), btn = $("nlPwGo"), nw = $("nlNew").value;
  msg.textContent = "";
  if (!n || !noLock()) return;
  if (Array.from(nw).length < PW_MIN) { msg.textContent = tr("Mindestens {n} Zeichen.", { n: PW_MIN }); return; }
  if (nw !== $("nlNew2").value) { msg.textContent = tr("Die Passwörter stimmen nicht überein."); return; }
  const secret = String(n.noLockGet("vault") || "");
  if (!secret) { msg.textContent = tr("Das hat nicht geklappt."); return; }
  btn.disabled = true; btn.textContent = tr("Einen Moment …");
  try {
    await changePassword(secret, nw);
    lsDel("chiffre.nolock"); n.noLockClear("vault"); n.noLockClear("backup"); bkCache = null;
    $("nlNew").value = ""; $("nlNew2").value = ""; genClear("genNl");
    refreshNoLockUI(); render(); refreshBackupInfo(); refreshBackupHint(); refreshBio(); refreshLockNote(); refreshWipeNote();
    try { refreshGroups(); refreshSetSums(); } catch (x) {}
    toast("Passwort festgelegt. Chiffre fragt es ab jetzt beim Öffnen ab.");
  } catch (err) { msg.textContent = err.message || tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; btn.textContent = tr("Passwort festlegen"); }
}
async function onNlOn(e) {   // mit Passwort -> ohne Passwort
  e.preventDefault();
  const n = nlNative(), msg = $("nlOnMsg"), btn = $("nlOnGo"), pw = $("nlOnPw").value;
  msg.textContent = "";
  if (!n || noLock()) return;
  if (!pw) { msg.textContent = tr("Bitte das aktuelle Passwort eingeben."); return; }
  btn.disabled = true; btn.textContent = tr("Einen Moment …");
  const secret = nlSecret();
  try {
    if (!n.noLockSet("vault", secret)) throw new Error(tr("Der Schlüsselspeicher des Geräts ist nicht verfügbar."));
    try { await changePassword(pw, secret); } catch (err) { n.noLockClear("vault"); throw err; }
    lsSet("chiffre.nolock", "1");
    // Was ein Passwort voraussetzt, wird ausgeschaltet
    try { if (bioNative()) window.ChiffreNative.disableBiometric(); } catch (x) {}
    ["chiffre.bioCode", "chiffre.bioLocked", "chiffre.codeFails", "chiffre.duress", "chiffre.fails"].forEach(lsDel);
    lsSet("chiffre.wipeAfter", 0);
    $("nlOnPw").value = ""; $("nlOnMore").open = false;
    refreshNoLockUI(); render(); refreshBackupInfo(); refreshBackupHint(); refreshBio(); refreshWipeNote();
    try { refreshGroups(); refreshSetSums(); } catch (x) {}
    // In Einfach wird das Sicherungspasswort erst beim ersten Sichern erfragt
    toast(advMode() ? "Chiffre öffnet sich jetzt ohne Passwort. Lege unter Sicherung ein Sicherungspasswort fest." : "Chiffre öffnet sich jetzt ohne Passwort. Beim ersten Sichern legst du ein Sicherungspasswort fest.", 4000);
  } catch (err) { msg.textContent = err.message || tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; btn.textContent = tr("Ohne Passwort öffnen"); }
}
function onBkPwSet(e) {
  e.preventDefault();
  const n = nlNative(), msg = $("bkPwMsg"), pw = $("bkPw1").value;
  msg.textContent = "";
  if (!n || !noLock()) return;
  if (Array.from(pw).length < PW_MIN) { msg.textContent = tr("Mindestens {n} Zeichen.", { n: PW_MIN }); return; }
  if (pw !== $("bkPw2").value) { msg.textContent = tr("Die Passwörter stimmen nicht überein."); return; }
  if (!n.noLockSet("backup", pw)) { msg.textContent = tr("Das hat nicht geklappt."); return; }
  bkCache = null; lsDel("chiffre.bkDirSig"); if (lsGet("chiffre.bkDirErr") === "nopw") lsDel("chiffre.bkDirErr");
  $("bkPw1").value = ""; $("bkPw2").value = ""; $("bkPwForm").hidden = true;
  const ask = bkPwAsk; bkPwAsk = false; bkPwEditing = false;
  refreshNoLockUI(); refreshBackupDir();
  toast("Sicherungspasswort festgelegt. Ältere Sicherungen gelten weiter mit ihrem alten Passwort.");
  if (ask === "file") onExportFile();   // im einfachen Modus ging es ums Sichern: gleich weitermachen
}
async function onPwChange(e) {
  e.preventDefault();
  const msg = $("pwChMsg"), note = $("pwChNote"), btn = $("pwChGo");
  msg.textContent = ""; note.textContent = "";
  const oldPw = $("pwOld").value, nw = $("pwNew").value;
  if (!oldPw) { msg.textContent = tr("Bitte das aktuelle Passwort eingeben."); return; }
  if (Array.from(nw).length < PW_MIN) { msg.textContent = tr("Mindestens {n} Zeichen.", { n: PW_MIN }); return; }
  if (nw !== $("pwNew2").value) { msg.textContent = tr("Die Passwörter stimmen nicht überein."); return; }
  if (nw === oldPw) { msg.textContent = tr("Das neue Passwort ist gleich dem aktuellen."); return; }
  btn.disabled = true; btn.textContent = tr("Einen Moment …");
  try {
    const r = await changePassword(oldPw, nw);
    $("pwOld").value = ""; $("pwNew").value = ""; $("pwNew2").value = ""; genClear("genCh");
    $("pwNew").dispatchEvent(new Event("input"));
    render(); refreshBackupInfo(); refreshBackupHint(); refreshBio();
    note.textContent = tr("Passwort geändert.") + " " + tr("Ältere Sicherungen gelten weiter nur mit dem alten Passwort. Lege jetzt eine neue Sicherung an.") + (r.bioWasOn ? " " + tr("Der Fingerabdruck wurde ausgeschaltet. Richte ihn unter Fingerabdruck neu ein.") : "");
    toast("Passwort geändert");
  } catch (err) { msg.textContent = err.message || tr("Das hat nicht geklappt."); }
  finally { btn.disabled = false; btn.textContent = tr("Passwort ändern"); }
}
function initBiometric() {
  const n = bioNative();
  if (!n) return;
  $("bioForm").addEventListener("submit", onBioEnable);
  $("bioOff").addEventListener("click", () => { bioPendingKind = "off"; bioFolded = true; try { n.disableBiometric(); } catch (e) { bioPendingKind = ""; } });
  $("bioStart").addEventListener("click", () => { bioFolded = false; $("bioMsg").textContent = ""; refreshBio(); try { $("bioPw").focus(); } catch (e) {} });
  $("codeForm").addEventListener("submit", onCodeSetup);
  $("codeOff").addEventListener("click", onCodeOff);
  $("dzForm").addEventListener("submit", onDuressSetup);
  $("dzOff").addEventListener("click", onDuressOff);
  $("codeBox").addEventListener("submit", onCodeSubmit);
  $("codeScr").addEventListener("change", () => { if ($("codeScr").checked) lsSet("chiffre.codeScramble", "1"); else lsDel("chiffre.codeScramble"); });
  $("codeVib").addEventListener("change", () => { if ($("codeVib").checked) lsDel("chiffre.codeVib"); else lsSet("chiffre.codeVib", "0"); });
  $("codeCancel").addEventListener("click", () => lockSwap(hideCodeBox, $("lockForm")));
  $("pwSel").addEventListener("change", () => {
    try { localStorage.setItem("chiffre.pwEvery", $("pwSel").value); } catch (e) {}
    refreshPwNext();
  });
  // Tippen bekommt immer eine sichtbare Antwort: die alte Meldung verschwindet, dann kommt das Fenster oder ein neuer Hinweis
  $("bioBtn").addEventListener("click", () => { $("lockMsg").textContent = ""; $("lockDiag").textContent = ""; $("lockDiag").hidden = true; try { n.unlockBiometric(); } catch (e) {} });
  window.chiffreBioWanted = () => bioWanted();
  window.chiffreDiag = s => diag("fp", String(s || "").slice(0, 80));   // Fingerabdruck-Schritte der Hülle (nur Zustände und Fehlercodes)
  // Antwort der App-Hülle auf Einrichten, Ausschalten oder Ungültigwerden
  window.chiffreBioState = (enabled, code, detail) => {
    $("bioPw").value = ""; codeFieldsClear();
    const kind = bioPendingKind; bioPendingKind = "";
    // Nur Einrichten, Ausschalten oder Ungültigwerden ändern den Code-Stand. Eine Fehlermeldung beim Entsperren (enabled bleibt true, kind leer) lässt alles, wie es ist.
    if (!enabled) { lsDel("chiffre.bioCode"); lsDel("chiffre.bioLocked"); lsDel("chiffre.codeFails"); lsDel("chiffre.duress"); lsDel("chiffre.bioReseal"); }
    else if (kind) { if (kind === "code") lsSet("chiffre.bioCode", "1"); else lsDel("chiffre.bioCode"); lsDel("chiffre.bioLocked"); lsDel("chiffre.codeFails"); lsDel("chiffre.duress"); lsDel("chiffre.bioReseal"); }
    else if (code === "reseal") lsSet("chiffre.bioReseal", "1");   // nach der nächsten Passworteingabe neu einrichten (bioReseal)
    let text = bioMsgText(code);
    if (text && detail) text += " (" + String(detail).slice(0, 60) + ")";   // Fehlercode von Android, hilft bei der Suche nach der Ursache
    $("bioMsg").textContent = text;
    // Auf dem Sperrbildschirm steht der Fehlercode klein unter den Knöpfen: der Platz für die Meldung ist auf zwei
    // Zeilen bemessen (siehe #lockMsg), so springt nichts
    if (!key && text) {
      $("lockMsg").textContent = bioMsgText(code);
      $("lockDiag").textContent = detail ? tr("Fehlercode: {c}", { c: String(detail).slice(0, 60) }) : "";
      $("lockDiag").hidden = !detail;
    }
    refreshBio();
    if (dzPending && (!enabled || code)) { dzPending = null; $("dzMsg").textContent = text || tr("Das hat nicht geklappt."); }
    if (!enabled && kind === "off" && !code) toast("Fingerabdruck ist ausgeschaltet");
    if (enabled && key && kind) toast(kind === "code" ? "Code ist eingerichtet" : kind === "nocode" ? "Code ausgeschaltet" : "Fingerabdruck ist eingerichtet");
  };
  // Der Fingerabdruck war richtig, die Hülle liefert das gemerkte Passwort (Base64 von UTF-8)
  window.chiffreBioUnlock = async b64 => {
    if (dzPending) { const p = dzPending; dzPending = null; await duressFinish(p, b64); return; }
    lsDel("chiffre.bioReseal");   // der Schlüssel hat wieder geklappt: kein Neueinrichten nötig
    if (key) return;
    if (pwDue()) { $("lockMsg").textContent = tr(PW_HINT); refreshBio(); return; }
    let pw = "";
    try { pw = new TextDecoder().decode(Uint8Array.from(atob(b64), c => c.charCodeAt(0))); } catch (e) {}
    if (pw.startsWith(CODE_PREFIX)) { if (bioLocked()) { refreshBio(); return; } showCodeBox(pw); return; }
    $("lockMsg").textContent = "";
    let ok = false, broken = false;
    try { ok = pw ? await unlockWithPassword(pw) : false; } catch (e) { broken = true; diag("bio-entsperren-fehler", String(e && e.message || e).slice(0, 30)); }
    pw = "";
    if (broken) { $("lockMsg").textContent = tr("Das hat gerade nicht geklappt. Versuche es noch einmal oder gib dein Passwort ein."); refreshBio(); return; }   // Fingerabdruck bleibt eingeschaltet
    if (!ok) {
      try { n.disableBiometric(); } catch (e) {}
      $("lockMsg").textContent = tr("Das gemerkte Passwort passt nicht mehr. Gib dein Passwort ein.");
    }
  };
  refreshBio();
}

/* Verfallsauswahl */
const options = [["1 Stunde", 1 / 24], ["6 Stunden", 0.25], ["1 Tag", 1], ["1 Woche", 7], ["1 Monat", 30], ["3 Monate", 90]];
let expiryRestored = false, expiryMore = false;
const EXPIRY_MAIN = new Set(["1 Tag", "1 Woche", "1 Monat"]);   // der Rest steht hinter "Mehr"
function buildChips() {
  const box = $("expiryChips");
  if (!expiryRestored) {
    // zuletzt gewählte Ablaufzeit merken, damit man sie nicht jedes Mal neu wählt
    expiryRestored = true;
    let last = null; try { last = localStorage.getItem("chiffre.expiry"); } catch (e) {}
    if (last === "never") chosen = { never: true };
    else { const o = options.find(([l]) => l === last); if (o) chosen = { label: o[0], days: o[1] }; }
    $("autoWrap").hidden = !!chosen.never;
  }
  // Vier Knöpfe reichen im Alltag; ein gewählter seltener Wert bleibt sichtbar, auch wenn "Mehr" zu ist
  const items = [];
  const show = (isMain, isChosen) => isMain || expiryMore || isChosen;
  for (const [label, days] of options) {
    const on = !chosen.custom && !chosen.never && chosen.days === days;
    if (!show(EXPIRY_MAIN.has(label), on)) continue;
    items.push(h("button", {
      class: "chip", type: "button", "aria-pressed": String(on),
      onclick: () => { chosen = { label, days }; lsSet("chiffre.expiry", label); $("customWrap").hidden = true; $("autoWrap").hidden = false; buildChips(); }
    }, tr(label)));
  }
  if (show(false, !!chosen.custom)) items.push(h("button", {
    class: "chip", type: "button", "aria-pressed": String(!!chosen.custom),
    onclick: () => { chosen = { custom: true }; $("customWrap").hidden = false; $("autoWrap").hidden = false; buildChips(); $("customDate").focus(); }
  }, tr("Eigene Zeit")));
  items.push(h("button", {
    class: "chip", type: "button", "aria-pressed": String(!!chosen.never),
    onclick: () => { chosen = { never: true }; lsSet("chiffre.expiry", "never"); $("customWrap").hidden = true; $("autoWrap").hidden = true; buildChips(); }
  }, tr("Ohne Ablauf")));
  items.push(h("button", {
    class: "chip more-chip", type: "button", "aria-expanded": String(expiryMore),
    onclick: () => { expiryMore = !expiryMore; buildChips(); }
  }, tr(expiryMore ? "Weniger" : "Mehr")));
  box.replaceChildren(...items);
  refreshMore();
  refreshRemindHint();
}

/* Sprache wechseln, ohne die App zu sperren */
function setLang(mode) {
  try { if (mode === "de" || mode === "en") localStorage.setItem("chiffre.lang", mode); else localStorage.removeItem("chiffre.lang"); } catch (e) {}
  applyLang();
}
/* Die Android-Hülle baut Benachrichtigungen, Kanalnamen, den Morgen-Überblick, das Fingerabdruck-Fenster und kurze
   Meldungen selbst. Sie bekommt die Sprache, die Chiffre gerade zeigt, damit dort nicht die Systemsprache steht. */
function tellNativeLang() {
  const n = window.ChiffreNative;
  if (n && typeof n.setLanguage === "function") { try { n.setLanguage(LANG); } catch (e) {} }
}
function applyLang() {
  LANG = resolveLang();
  tellNativeLang();
  dateFmt = new Intl.DateTimeFormat(locale(), { day: "numeric", month: "short", year: "numeric" });
  applyDom(); showStoreState();
  buildChips(); buildNewColor(); setNewColor(newColor); buildRemindChips($("remindChips"), $("remindNew"), null, $("remindField"));
  if ($("wHead")) buildWriter();
  document.querySelectorAll(".pwbox .eye").forEach(b => setEye(b, b.getAttribute("aria-pressed") === "true"));
  if (key) {
    render(); refreshBackupInfo(); refreshBackupHint(); refreshLockNote(); refreshWipeNote();
    if ($("wipeArm").hidden === false) onWipeSel();
  } else showLock();
  refreshBio(); refreshRemindStatus(); refreshThemeButtons(); refreshPwNextSafe();
}
function refreshPwNextSafe() { if (!$("pwWrap").hidden) refreshPwNext(); }

/* Start */
(function init() {
  applySystemColors();
  applyTheme();
  applyFs();
  document.querySelectorAll("#themeChips .chip").forEach(b => b.addEventListener("click", () => setTheme(b.dataset.mode)));
  document.querySelectorAll("#startChips .chip").forEach(b => b.addEventListener("click", () => setStart(b.dataset.start)));
  document.querySelectorAll("#viewChips .chip").forEach(b => b.addEventListener("click", () => setView(b.dataset.view)));
  document.querySelectorAll("#focusBar .chip").forEach(b => b.addEventListener("click", () => setFocusAll(b.dataset.f === "all")));
  {   // auch zum Schieben: kurz nach links oder rechts wischen schaltet um
    const fb = $("focusBar"); let x0 = null;
    fb.addEventListener("pointerdown", e => { x0 = e.clientX; });
    let swiped = 0;   // nach dem Wischen kommt (mit Maus) noch ein Klick auf denselben Knopf: der darf nicht zurückschalten
    fb.addEventListener("pointerup", e => { if (x0 === null) return; const dx = e.clientX - x0; x0 = null; if (Math.abs(dx) > 24) { swiped = Date.now(); setFocusAll(dx > 0); } });
    fb.addEventListener("pointercancel", () => { x0 = null; });
    fb.addEventListener("click", e => { if (swiped && Date.now() - swiped < 400) { e.stopPropagation(); e.preventDefault(); } swiped = 0; }, true);
  }
  window.addEventListener("resize", placeFocusThumb);
  try { if (window.ResizeObserver) new ResizeObserver(() => placeFocusThumb()).observe($("focusBar")); } catch (e) {}   // sichtbar geworden: Markierung nachziehen
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(placeFocusThumb);
  document.querySelectorAll("#tapChips .chip").forEach(b => b.addEventListener("click", () => setTap(b.dataset.tap)));
  $("menuSheet").addEventListener("change", () => setTimeout(() => { try { refreshSetSums(); } catch (e) {} }, 0));   // Zusammenfassungen sofort nachziehen
  // Umschalter Einfach | Erweitert: Erweitert erst nach einer kurzen, ruhigen Rückfrage (jedes Mal), zurück zu Einfach sofort
  $("modeSimple").addEventListener("click", () => { if (advMode()) { setAdvMode("simple"); refreshAdvNote(); } });
  $("modeAdv").addEventListener("click", () => { if (!advMode()) askAdvanced(); });
  document.querySelectorAll("#fsChips .chip").forEach(b => b.addEventListener("click", () => setFs(b.dataset.fs)));
  document.querySelectorAll("#sortChips .chip").forEach(b => b.addEventListener("click", () => setSort(b.dataset.sort)));
  document.querySelectorAll("#langChips .chip").forEach(b => b.addEventListener("click", () => setLang(b.dataset.lang)));
  applyView();
  document.querySelectorAll("#paletteChips .chip").forEach(b => b.addEventListener("click", () => setPalette(b.dataset.pal)));
  document.querySelectorAll("#oledChips .chip").forEach(b => b.addEventListener("click", () => setOled(b.dataset.oled === "1")));
  if (window.matchMedia) { try { matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme); } catch (e) {} }
  refreshThemeButtons();
  try { localStorage.setItem("chiffre.probe", "1"); localStorage.removeItem("chiffre.probe"); } catch (e) { storageOk = false; memOnly = true; }
  const tomorrow = new Date(Date.now() + DAY);
  $("customDate").min = toLocalInput(Date.now()); void tomorrow;
  (() => { const li = document.querySelector("#lockView .lock-icon"); if (li) { const lg = logoSvg(); lg.querySelectorAll(".seg").forEach((sg, i) => sg.style.setProperty("--i", i)); li.replaceChildren(lg); li.classList.add("lock-ring"); } })();
  rowifyPanel($("themePanel"), [
    ["Darstellung", [["themeChips", "Hell, dunkel oder wie im System"], ["oledChips", "Nur im dunklen Modus"], ["paletteChips", "Akzent- und Hintergrundton"]]],
    ["Schrift & Sprache", [["fsChips", "Textgröße in Notizen und Menüs"], ["langChips", "Sprache der App"]]]]);
  buildMoreRows();
  buildSecRows();   // vor collectI18n: die Überschriften werden mit übersetzt
  collectI18n(); applyDom();
  window.addEventListener("scroll", onFilterScroll, { passive: true });
  addEyes();
  $("moreOpts").addEventListener("change", refreshMore);
  $("remindNew").addEventListener("change", refreshMore);
  $("remindNew").addEventListener("input", refreshMore);
  buildChips();
  const canAdd = refreshNewDraw;
  initDraw();
  $("imgNew").addEventListener("click", () => pickImages(false, newImgs, refreshNewDraw));
  $("camNew").addEventListener("click", () => pickImages(true, newImgs, refreshNewDraw));
  $("imgFile").addEventListener("change", e => onImgFiles(e.target));
  $("camFile").addEventListener("change", e => onImgFiles(e.target));
  $("pdfFile").addEventListener("change", e => onImgFiles(e.target));
  $("imgClose").addEventListener("click", closeViewer);
  $("imgPrev").addEventListener("click", () => stepViewer(-1));
  $("imgNext").addEventListener("click", () => stepViewer(1));
  // Antippen vergrößert nicht (seit 1.45.78): ein Tipp zu viel beim Öffnen soll die Seite nicht verschieben. Vergrößern geht mit zwei Fingern.
  initViewerSwipe(); initViewerZoom();
  $("drawNew").addEventListener("click", () => openDraw(newDraw, r => { newDraw = r; refreshNewDraw(); }));
  $("composer").addEventListener("input", canAdd);
  $("composer").addEventListener("input", saveDraftSoon); $("titleNew").addEventListener("input", saveDraftSoon);
  document.addEventListener("visibilitychange", () => { if (document.hidden) saveDraftNow(); });   // Android kann die App im Hintergrund beenden
  bindLinkTrigger($("composer"), pickNewLink);
  $("titleNew").addEventListener("input", canAdd);
  $("titleNew").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); if (e.ctrlKey || e.metaKey) addNote(); else $("composer").focus(); }
  });
  $("composer").addEventListener("keydown", e => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") addNote(); });
  $("addBtn").addEventListener("click", addNote);
  $("lockForm").addEventListener("submit", onLockSubmit);
  bindMeter($("pw"), $("pwMeter"), $("pwMeterText"));
  bindGen();
  bindMeter($("pwNew"), $("pwNewMeter"), $("pwNewMeterText"));
  $("pwChForm").addEventListener("submit", onPwChange);
  $("nlPwForm").addEventListener("submit", onNlPwSet);
  $("nlWipeBtn").addEventListener("click", () => { $("nlWipeBtn").hidden = true; $("nlWipeBox").hidden = false; $("nlWipeWord").value = ""; $("nlWipeGo").disabled = true; $("nlWipeWord").focus(); });
  $("nlWipeCancel").addEventListener("click", nlWipeReset);
  $("nlWipeWord").addEventListener("input", () => { $("nlWipeGo").disabled = !wipeWordOk("nlWipeWord"); });
  $("nlWipeBox").addEventListener("submit", onNlWipe);
  $("nlOnForm").addEventListener("submit", onNlOn);
  $("bkPwForm").addEventListener("submit", onBkPwSet);
  $("bkPwEdit").addEventListener("click", () => { bkPwEditing = true; $("bkPwForm").hidden = false; refreshNoLockUI(); try { $("bkPw1").focus(); } catch (e) {} });
  $("bkPwCancel").addEventListener("click", () => { bkPwEditing = false; $("bkPw1").value = ""; $("bkPw2").value = ""; $("bkPwMsg").textContent = ""; refreshNoLockUI(); });
  $("nlStart").addEventListener("click", onNoLockStart);
  $("lockBtn").addEventListener("click", lock);
  $("menuBtn").addEventListener("click", openMenu);
  initSwipe(); initKeepFocus(); initWriter(); initMenuFit(); initLockFit();
  bindFieldFill(document.querySelector('label.field[for="composer"]'), $("composer"));
  buildNewColor();
  initDiag();
  initSelection();
  initKeyboardWatch();
  nbarInit();
  initTileLayout();
  initSmoothDetails();
  initPanelGlide();
  $("menuClose").addEventListener("click", () => { if (!leaveSub()) closeMenu(); });
  { const hb = h("button", { class: "btn icon sub-help", type: "button", id: "subHelp", "aria-label": tr("Hilfe"), hidden: "" }, svgIcon("help")); $("subHead").after(hb); hb.addEventListener("click", openSubHelp); }
  document.querySelectorAll("#menuSheet .setcard > details.panel > summary").forEach(sm => sm.addEventListener("click", e => {
    const d = sm.parentElement;
    if (d.classList.contains("sub-open")) return;
    e.preventDefault(); openSub(d);
  }));
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeMenu(); });
  $("resetBtn").addEventListener("click", onReset);
  $("wipeWord").addEventListener("input", () => { $("wipeGo").disabled = !wipeWordOk(); });
  $("wipeBox").addEventListener("submit", onWipe);
  $("wipeCancel").addEventListener("click", () => {
    $("wipeBox").hidden = true; $("wipeWord").value = ""; $("wipeGo").disabled = true;
    ["transform", "transition", "transformOrigin", "willChange"].forEach(k => { $("wipeBox").style[k] = ""; });   // Reste vom Zurückwischen
    $("wipeScrim").style.opacity = ""; $("wipeScrim").style.transition = "";
    checkBack();
  });
  $("wipeScrim").addEventListener("click", () => $("wipeCancel").click());   // Tippen daneben schließt wie „Abbrechen“
  $("restoreToggle").addEventListener("click", () => { $("wipeBox").hidden = true; $("restoreBox").hidden = !$("restoreBox").hidden; });
  $("restoreBox").addEventListener("submit", onRestore);
  $("impForm").addEventListener("submit", onImport);
  $("expDownload").addEventListener("click", onExportFile);
  tellNativeLang();   // auch ohne Wechsel: Meldungen bei geschlossener App kommen in dieser Sprache
  initReminders();
  refreshRemindHint();
  initBiometric();
  $("ckNew").addEventListener("click", () => toggleChecklistText($("composer")));
  $("attachToggle").addEventListener("click", () => {
    const open = $("attachMore").hidden;
    $("attachToggle").setAttribute("aria-expanded", String(open));
    slideToggle($("attachMore"), open);
  });
  bindChecklistKeys($("composer"));
  $("searchBox").addEventListener("input", () => { searchQ = $("searchBox").value; $("searchClear").hidden = !searchQ; render(); });
  $("searchClear").addEventListener("click", () => { searchQ = ""; $("searchBox").value = ""; $("searchClear").hidden = true; render(); $("searchBox").focus(); });
  $("lockSel").addEventListener("change", () => { lsSet("chiffre.lockAfter", $("lockSel").value); pushLockDelay(); refreshLockNote(); });
  $("wipeSel").addEventListener("change", onWipeSel);
  $("wipeArmOk").addEventListener("click", onWipeArmOk);
  $("wipeArmNo").addEventListener("click", onWipeArmNo);
  $("bkSel").addEventListener("change", () => { lsSet("chiffre.backupEvery", $("bkSel").value); refreshBackupHint(); refreshBackupInfo(); });
  $("bkRemind").addEventListener("change", e => { lsSet("chiffre.backupEvery", e.target.checked ? 28 : 0); refreshBackupHint(); refreshBackupInfo(); });
  ["click", "change"].forEach(ev => $("menuSheet").addEventListener(ev, () => setTimeout(refreshSetSums, 60)));
  $("aboutLogo").append(logoSvg());   // der Name steht schon im Titel „Über Chiffre“ (seit 1.47.0)
  $("aboutVer").textContent = ABOUT.version;
  refreshKdfLine();
  $("aboutName").textContent = ABOUT.name;
  $("aboutMail").textContent = ABOUT.mail;
  $("aboutRepo").textContent = ABOUT.repo;
  $("aboutMailCopy").addEventListener("click", () => copyPlain(ABOUT.mail));
  $("aboutRepoCopy").addEventListener("click", () => copyPlain(ABOUT.repo));
  $("aboutWeb").textContent = ABOUT.web;
  $("aboutWebCopy").addEventListener("click", () => copyPlain("https://" + ABOUT.web));
  $("bkNow").addEventListener("click", () => { openMenu(); $("backup").open = true; $("backup").scrollIntoView({ block: "start" }); });
  $("bkLater").addEventListener("click", () => { lsSet("chiffre.bkSnooze", Date.now() + 3 * DAY); refreshBackupHint(); });
  document.addEventListener("click", e => { if (e.target && e.target.type === "file") pickerUntil = Date.now() + 120000; }, true);
  pushLockDelay();
  refreshLockNote(); refreshWipeNote(); refreshBackupInfo(); refreshBackupDir();
  window.chiffreSaved = onFileSaved;
  $("storeOk").addEventListener("click", () => { lsSet("chiffre.storeSnooze", Date.now() + 7 * DAY); refreshStoreHint(); });
  $("bkDirPick").addEventListener("click", () => { const n = bkNative(); if (n) { pickerUntil = Date.now() + 120000; n.pickBackupDir(); } });
  $("bkDirNow").addEventListener("click", onBkDirNow);
  $("bkDirOff").addEventListener("click", onBkDirOff);
  $("bkDirMode").addEventListener("change", () => { lsSet("chiffre.bkDirMode", $("bkDirMode").checked ? "lock" : "hand"); });
  window.chiffreBackupDir = () => {   // die Android-Ordnerauswahl ist fertig
    lsSet("chiffre.bkDirSet", "1"); lsDel("chiffre.bkDirErr"); lsDel("chiffre.bkDirSig"); lsDel("chiffre.bkDirWarn");
    refreshBackupDir();
    if (key) onBkDirNow();
  };
  document.addEventListener("visibilitychange", () => {
    // Ein offenes Codefeld gilt nur, solange Chiffre vorne ist: der erkannte Fingerabdruck verfällt beim Verlassen (seit 1.47.0)
    if (document.hidden) { hiddenAt = Date.now(); cf1Hide(); if (codePending) hideCodeBox(); return; }
    if (!key) { if (!nativeLock() && hiddenAt && Date.now() - hiddenAt >= lockDelay() * 1000) lockGen++; hiddenAt = 0; return; }
    // In der App sperrt die Hülle selbst (sie kennt auch die Dateiauswahl des Systems).
    const picking = Date.now() < pickerUntil;
    pickerUntil = 0;
    // Zurück aus Kamera, Galerie oder Dateiauswahl: eine offene Notiz im Bearbeiten nicht neu aufbauen, sonst gehen ungespeicherte
    // Änderungen verloren und das gerade eingelesene Foto landet im alten, entfernten Editor
    if (!nativeLock() && !picking && hiddenAt && Date.now() - hiddenAt >= lockDelay() * 1000) { lock(); bioAuto(); } else if (openId === null) render();
    hiddenAt = 0;
  });
  window.chiffreLock = () => {
    if (noLock()) { if (key) bkDirAuto(); return; }   // ohne Passwort gibt es nichts zu sperren; der Sicherungsordner wird trotzdem beim Verlassen aktuell gehalten
    if (key) { lock(); bioAuto(); } else lockGen++;
  };   // läuft gerade ein Entsperren, öffnet es danach nicht
  // Zurück-Taste der App-Hülle: schließt zuerst die Einstellungen
  window.chiffreBack = () => { if (wipeOpen()) { $("wipeCancel").click(); return true; } if (colorDlg) { closeColorDlg(null); return true; } if (iv.open) { closeViewer(); return true; } if (dr.open) { closeDraw(true); return true; } if (actEl) { closeActions(); return true; } if (!$("menuSheet").hidden) { if (!leaveSub()) closeMenu(); return true; } if (selecting()) { clearSelection(); return true; } if (openId || readId) return closeNote(); if (document.body.classList.contains("tidy") && curPage === "write") { showPage("notes"); return true; } return false; };
  /* Zurückwischen (Android 13+): die Hülle meldet sich nur an, solange hier etwas zu schließen ist; sonst geht Zurück wie gewohnt aus der App.
     Ab Android 14 mit Vorschau: das Fenster folgt dem Finger, dahinter ist schon die Liste zu sehen. */
  let backEl = null, backEdge = 0, backSheet = false;
  /* Diagnose der Zugphase (seit 1.45.93): Schritte vom Finger, größte Lücke zwischen zwei Schritten und Bildabstände während des
     Ziehens und des Hinausgleitens. Nur Zeiten, nie Inhalt. */
  let backT = null;
  const backFrames = b => {
    let last = performance.now();
    const f = () => {
      const t = performance.now(), d = t - last; last = t; b.frames++;
      if (d > b.fmax) b.fmax = d; if (d > 25) b.slow++;
      if (t < b.until) requestAnimationFrame(f);
      else diag("zurueck-bilder", b.frames + " bilder, groesste luecke " + Math.round(b.fmax) + "ms, ueber 25ms " + b.slow);
    };
    requestAnimationFrame(f);
  };
  const backDiag = what => {
    const b = backT; backT = null; backDrag = false; if (!b) return;
    const t = performance.now();
    diag(what, b.n + " schritte, erster nach " + (b.first ? Math.round(b.first - b.t0) : "-") + "ms, groesste luecke " + Math.round(b.gap) + "ms, " + Math.round(t - b.t0) + "ms");
    b.until = t + 600;   // das Hinausgleiten noch mit beobachten
  };
  window.chiffreBackStart = edge => {
    nbarOff();   // die Android-Leiste sofort weg, die der Seite übernimmt (seit 1.46.2)
    stopBackWarm("wischen");
    backEdge = edge ? 1 : 0;
    backSheet = false;
    const sheet = wipeOpen() ? [$("wipeBox"), $("wipeScrim")] : colorDlg ? [colorDlg.panel, colorDlg.scrim] : iv.open ? null : dr.open ? [$("drawSheet"), null] : actEl ? [actEl.querySelector(".act-panel"), actEl.querySelector(".act-scrim")] : null;
    if (sheet && sheet[0]) { backSheet = true; sheet[0]._backScrim = sheet[1]; }
    backEl = sheet ? sheet[0] : iv.open ? $("imgSheet") : !$("menuSheet").hidden ? $("menuSheet") : (!dr.open && !selecting() && (openId || readId)) ? openSheet() : null;
    if (backEl && backEl._slideEnd) backEl._slideEnd();   // noch im Hereingleiten: das Wischen beginnt an der fertigen Lage
    if (backEl && backEl.id === "menuSheet" && !backSheet) subUnderShow();   // in einer Unterseite: dahinter liegt schon die Übersicht
    noteSlotPeek(backEl && !backSheet && backEl.matches && backEl.matches("li.note.open") ? backEl : null);   // hinter einer Notiz: ihre Karte
    if (backEl) { backEl.style.transition = "none"; backEl.style.transformOrigin = backSheet ? "50% 100%" : backEdge ? "15% 50%" : "85% 50%"; backEl.style.willChange = "transform"; }
    const t0 = performance.now();
    backDrag = true;
    backT = { t0, first: 0, last: 0, n: 0, gap: 0, frames: 0, fmax: 0, slow: 0, until: t0 + 10000 };
    diag("zurueck-start", (backEdge ? "links" : "rechts") + (backEl ? " " + (backEl.tagName || "").toLowerCase() : " nichts") + (backWarm === 2 ? " vorgewaermt" : ""));
    backFrames(backT);
  };
  window.chiffreBackProgress = p => {
    if (backT) { const t = performance.now(); if (backT.last) backT.gap = Math.max(backT.gap, t - backT.last); else backT.first = t; backT.last = t; backT.n++; }
    if (!backEl) return;
    const q = Math.max(0, Math.min(1, +p || 0)), e = 1 - Math.pow(1 - q, 2);
    if (backSheet) backSheetLook(backEl, e); else backLook(backEl, e, backEdge);
  };
  const backReset = el => { if (!el) return; ["transform", "transition", "borderRadius", "overflow", "transformOrigin", "willChange", "boxShadow"].forEach(k => { el.style[k] = ""; }); };
  window.chiffreBackCancel = () => {
    backDiag("zurueck-abbruch");
    const el = backEl; backEl = null; if (!el) return;
    el.style.transition = "transform 0.2s cubic-bezier(0.2, 0, 0, 1), border-radius 0.2s";
    el.style.transform = "none"; if (!backSheet) el.style.borderRadius = "0px";
    const sc = el._backScrim; el._backScrim = null;
    if (sc) { sc.style.transition = "opacity 0.2s"; sc.style.opacity = ""; setTimeout(() => { sc.style.transition = ""; }, 220); }
    setTimeout(() => { backReset(el); if (!subAnim) subUnderDrop(); if (!backEl) noteSlotPeek(null); }, 220);
  };
  // Loslassen: das Fenster gleitet aus seiner Wischlage weiter hinaus (statt erst zurückzuspringen und dann zu verschwinden)
  window.chiffreBackCommit = () => {
    backDiag("zurueck-los");
    const el = backEl; backEl = null;
    backOut = el ? { edge: backEdge } : null;
    let r = false;
    try { r = window.chiffreBack(); } finally { backOut = null; if (!el || !el._exiting) backReset(el); if (el) el._backScrim = null; }   // gleitet es hinaus, räumt das Ende auf
    return r;
  };
  setInterval(checkBack, 150);
  document.addEventListener("keydown", e => { if (e.key === "Escape" && (actEl || openId || readId) && !iv.open && !dr.open && ($("menuSheet").hidden || actEl)) { e.preventDefault(); if (actEl) closeActions(); else closeNote(); } });
  if ("serviceWorker" in navigator && !window.ChiffreNative && /^https?:$/.test(location.protocol)) navigator.serviceWorker.register("sw.js").catch(() => {});
  showLock();
  // Gleitet das Startlogo in den Ring, kommt die Fingerabdruck-Abfrage erst danach (sonst schiebt sie sich in den Übergang)
  if (runIntro()) {
    let bioDone = false;
    const bioOnce = () => { if (!bioDone) { bioDone = true; setTimeout(bioAuto, 60); if (!key) scheduleBackWarm(250); } };
    window.chiffreSplashDone = bioOnce;
    setTimeout(bioOnce, 1800);
  } else { setTimeout(bioAuto, 400); if (!key) scheduleBackWarm(600); }   // Vorwärmen fürs Zurückwischen schon auf dem Sperrbildschirm
})();
