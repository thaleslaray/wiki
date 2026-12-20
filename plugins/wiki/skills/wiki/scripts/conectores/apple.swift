// Os modelos da Apple, neste Mac e de graça, para as telas de um vídeo.
//   swift apple.swift pronto              -> "sim" ou o motivo de não estar pronto
//   swift apple.swift ocr ARQ...          -> JSON {arquivo: texto}   (Vision, VNRecognizeTextRequest)
//   swift apple.swift descrever ARQ...    -> JSON {arquivo: descrição} (Foundation Models, modelo do Apple Intelligence)
// Nada sai do computador.
import AppKit
import Foundation
import FoundationModels
import Vision

func imagem(_ caminho: String) -> CGImage? {
    guard let img = NSImage(contentsOf: URL(fileURLWithPath: caminho)) else { return nil }
    var r = CGRect(origin: .zero, size: img.size)
    return img.cgImage(forProposedRect: &r, context: nil, hints: nil)
}

func ocr(_ cg: CGImage) -> String {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = ["pt-BR", "en-US"]
    try? VNImageRequestHandler(cgImage: cg).perform([req])
    return (req.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " ")
}

let PEDIDO = """
Esta é uma tela de um vídeo tutorial. Diga o que ela mostra, em português e em poucas linhas: o tipo de tela \
(slide, código, terminal, página, app, diagrama ou pessoa falando), o título e os itens, comandos, endereços, \
números e rótulos visíveis, copiados como estão. Só o que está visível; o que não dá para ler, diga "ilegível". \
Se for só uma pessoa falando para a câmera, responda apenas "pessoa falando".
"""

func saida(_ d: [String: String]) {
    let j = try! JSONSerialization.data(withJSONObject: d, options: [.sortedKeys])
    print(String(data: j, encoding: .utf8)!)
}

let args = Array(CommandLine.arguments.dropFirst())
guard let modo = args.first else { print("uso: pronto | ocr ARQ... | descrever ARQ..."); exit(2) }
let arqs = Array(args.dropFirst())

switch modo {
case "pronto":
    switch SystemLanguageModel.default.availability {
    case .available: print("sim")
    case .unavailable(let motivo): print("não: \(motivo)")
    }
case "ocr":
    var d: [String: String] = [:]
    for a in arqs { if let cg = imagem(a) { d[a] = ocr(cg) } }
    saida(d)
case "descrever":
    var d: [String: String] = [:]
    for a in arqs {
        guard let cg = imagem(a) else { continue }
        let s = LanguageModelSession()  // uma sessão por tela: o contexto do modelo local é curto
        if let r = try? await s.respond(options: GenerationOptions(temperature: 0)) { PEDIDO; Attachment(cg) } {
            d[a] = r.content
        }
    }
    saida(d)
default:
    print("modo desconhecido: \(modo)"); exit(2)
}
