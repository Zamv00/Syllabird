"""Formule di Word (OMML) in LaTeX, per gli appunti Markdown (le mostra KaTeX).

Copre le strutture usate negli appunti: frazioni, apici e pedici, radici, somme e integrali,
parentesi, funzioni, limiti, accenti, matrici e sistemi. Il resto diventa il suo testo.
"""

from __future__ import annotations

M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
SIMBOLI = {
    "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta", "ε": r"\varepsilon", "ϵ": r"\epsilon", "ζ": r"\zeta",
    "η": r"\eta", "θ": r"\theta", "ϑ": r"\vartheta", "ι": r"\iota", "κ": r"\kappa", "λ": r"\lambda", "μ": r"\mu", "ν": r"\nu",
    "ξ": r"\xi", "π": r"\pi", "ρ": r"\rho", "σ": r"\sigma", "τ": r"\tau", "υ": r"\upsilon", "φ": r"\varphi", "ϕ": r"\phi",
    "χ": r"\chi", "ψ": r"\psi", "ω": r"\omega", "Γ": r"\Gamma", "Δ": r"\Delta", "Θ": r"\Theta", "Λ": r"\Lambda",
    "Ξ": r"\Xi", "Π": r"\Pi", "Σ": r"\Sigma", "Φ": r"\Phi", "Ψ": r"\Psi", "Ω": r"\Omega",
    "≤": r"\le", "≥": r"\ge", "≠": r"\neq", "≈": r"\approx", "≡": r"\equiv", "∼": r"\sim", "∝": r"\propto",
    "±": r"\pm", "∓": r"\mp", "×": r"\times", "·": r"\cdot", "⋅": r"\cdot", "÷": r"\div", "∘": r"\circ",
    "∈": r"\in", "∉": r"\notin", "∋": r"\ni", "⊂": r"\subset", "⊆": r"\subseteq", "⊃": r"\supset", "⊇": r"\supseteq",
    "∩": r"\cap", "∪": r"\cup", "∅": r"\emptyset", "∖": r"\setminus", "∀": r"\forall", "∃": r"\exists", "∄": r"\nexists",
    "¬": r"\neg", "∧": r"\land", "∨": r"\lor", "⇒": r"\Rightarrow", "⇐": r"\Leftarrow", "⇔": r"\Leftrightarrow",
    "→": r"\to", "←": r"\leftarrow", "↔": r"\leftrightarrow", "↦": r"\mapsto", "∞": r"\infty", "∂": r"\partial",
    "∇": r"\nabla", "∑": r"\sum", "∏": r"\prod", "∫": r"\int", "∬": r"\iint", "∮": r"\oint", "√": r"\surd",
    "…": r"\ldots", "⋯": r"\cdots", "⋮": r"\vdots", "°": r"^\circ", "′": "'", "ℝ": r"\mathbb{R}", "ℕ": r"\mathbb{N}",
    "ℤ": r"\mathbb{Z}", "ℚ": r"\mathbb{Q}", "ℂ": r"\mathbb{C}", "|": r"\vert ", "‖": r"\Vert ", "⟨": r"\langle", "⟩": r"\rangle",
    "{": r"\{", "}": r"\}", "%": r"\%", "#": r"\#", "&": r"\&", "_": r"\_", "$": r"\$", "\\": r"\backslash ",
}
FUNZIONI = {"sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh",
            "log", "ln", "lg", "exp", "lim", "max", "min", "sup", "inf", "det", "deg", "dim", "ker", "gcd", "arg", "liminf", "limsup"}
ACCENTI = {"̂": r"\hat", "̃": r"\tilde", "̄": r"\bar", "̅": r"\bar", "̇": r"\dot",
           "̈": r"\ddot", "⃗": r"\vec", "→": r"\vec", "́": r"\acute", "̀": r"\grave"}
GRANDI = {"∑": r"\sum", "∏": r"\prod", "∫": r"\int", "∬": r"\iint", "∭": r"\iiint", "∮": r"\oint", "⋃": r"\bigcup", "⋂": r"\bigcap"}
PARENTESI = {"(": "(", ")": ")", "[": "[", "]": "]", "{": r"\{", "}": r"\}", "|": "|", "‖": r"\Vert", "⟨": r"\langle",
             "⟩": r"\rangle", "⌊": r"\lfloor", "⌋": r"\rfloor", "⌈": r"\lceil", "⌉": r"\rceil", "": "."}


def _val(el, nome, predefinito=None):
    """Attributo m:val della proprietà nome (es. m:chr dentro m:naryPr)."""
    if el is None:
        return predefinito
    p = el.find(M + nome)
    return p.get(M + "val", predefinito) if p is not None else predefinito


def _testo(t: str) -> str:
    out = []
    for c in t:
        s = SIMBOLI.get(c, c)
        out.append(s + (" " if s.startswith("\\") and s[-1].isalpha() else ""))
    parola = "".join(out).strip()
    return "\\" + parola + " " if parola in FUNZIONI else "".join(out)


def _figlio(el, nome) -> str:
    c = el.find(M + nome)
    return latex(c) if c is not None else ""


def latex(el) -> str:
    """LaTeX di un elemento OMML e dei suoi figli."""
    tag = el.tag[len(M):] if el.tag.startswith(M) else ""
    if tag == "r":
        return "".join(_testo(t.text or "") for t in el.iter(M + "t"))
    if tag == "f":
        return r"\frac{%s}{%s}" % (_figlio(el, "num"), _figlio(el, "den"))
    if tag == "sSup":
        return "{%s}^{%s}" % (_figlio(el, "e"), _figlio(el, "sup"))
    if tag == "sSub":
        return "{%s}_{%s}" % (_figlio(el, "e"), _figlio(el, "sub"))
    if tag == "sSubSup":
        return "{%s}_{%s}^{%s}" % (_figlio(el, "e"), _figlio(el, "sub"), _figlio(el, "sup"))
    if tag == "sPre":
        return "{}_{%s}^{%s}{%s}" % (_figlio(el, "sub"), _figlio(el, "sup"), _figlio(el, "e"))
    if tag == "rad":
        grado = _figlio(el, "deg").strip()
        return r"\sqrt%s{%s}" % ("[%s]" % grado if grado else "", _figlio(el, "e"))
    if tag == "nary":
        pr = el.find(M + "naryPr")
        op = GRANDI.get(_val(pr, "chr", "∫"), r"\int")
        sub, sup = _figlio(el, "sub").strip(), _figlio(el, "sup").strip()
        return "%s%s%s{%s}" % (op, "_{%s}" % sub if sub else "", "^{%s}" % sup if sup else "", _figlio(el, "e"))
    if tag == "d":
        pr = el.find(M + "dPr")
        apre, chiude, sep = _val(pr, "begChr", "("), _val(pr, "endChr", ")"), _val(pr, "sepChr", "|")
        parti = [latex(e) for e in el.findall(M + "e")]
        sep = r" \vert " if sep == "|" else " %s " % SIMBOLI.get(sep, sep)
        return r"\left%s %s \right%s" % (PARENTESI.get(apre, apre), sep.join(parti), PARENTESI.get(chiude, chiude))
    if tag == "func":
        nome = _figlio(el, "fName").strip()
        return "%s{%s}" % (r"\operatorname{%s}" % nome if nome.isalpha() else nome, _figlio(el, "e"))  # già LaTeX (\sin, \lim_{…})
    if tag == "limLow":
        base = _figlio(el, "e").strip()
        if base in (r"\lim", r"\max", r"\min", r"\sup", r"\inf", r"\limsup", r"\liminf"):
            return "%s_{%s} " % (base, _figlio(el, "lim"))  # senza graffe KaTeX mette il pedice sotto
        return "{%s}_{%s}" % (base, _figlio(el, "lim"))
    if tag == "limUpp":
        return "{%s}^{%s}" % (_figlio(el, "e"), _figlio(el, "lim"))
    if tag == "acc":
        accento = ACCENTI.get(_val(el.find(M + "accPr"), "chr", "̂"), r"\hat")
        return "%s{%s}" % (accento, _figlio(el, "e"))
    if tag == "bar":
        sotto = _val(el.find(M + "barPr"), "pos", "top") == "bot"
        return r"%s{%s}" % (r"\underline" if sotto else r"\overline", _figlio(el, "e"))
    if tag == "eqArr":
        return r"\begin{aligned}%s\end{aligned}" % r" \\ ".join(latex(e) for e in el.findall(M + "e"))
    if tag == "m":
        righe = [" & ".join(latex(e) for e in r.findall(M + "e")) for r in el.findall(M + "mr")]
        return r"\begin{matrix}%s\end{matrix}" % r" \\ ".join(righe)
    if tag in ("rPr", "fPr", "dPr", "naryPr", "radPr", "sSupPr", "sSubPr", "sSubSupPr", "funcPr", "limLowPr",
               "limUppPr", "accPr", "barPr", "eqArrPr", "mPr", "ctrlPr", "boxPr", "borderBoxPr", "groupChrPr", "oMathParaPr"):
        return ""
    return "".join(latex(c) for c in el)  # oMath, e, num, den, box, groupChr...: il contenuto


def formula(el) -> str:
    """LaTeX compatto di una m:oMath o m:oMathPara."""
    return " ".join(latex(el).split())
