.pragma library

// Recursive-descent arithmetic parser. Nothing is ever evaluated as code.
// Grammar: expr = term (("+"|"-") term)* ; term = unary (("*"|"/"|"%"|implicit) unary)* ;
//          unary = ("+"|"-") unary | power ; power = postfix ("^" unary)? ; postfix = atom "!"?

const FUNCTIONS = {
    sqrt: Math.sqrt, racine: Math.sqrt, cbrt: Math.cbrt, abs: Math.abs, ln: Math.log, log: Math.log10, log2: Math.log2, exp: Math.exp,
    sin: Math.sin, cos: Math.cos, tan: Math.tan, asin: Math.asin, acos: Math.acos, atan: Math.atan,
    floor: Math.floor, ceil: Math.ceil, round: Math.round, arrondi: Math.round
};
const CONSTANTS = { pi: Math.PI, "π": Math.PI, tau: 2 * Math.PI, e: Math.E };

function tokenize(text) {
    const tokens = [];
    const source = text.replace(/×/g, "*").replace(/÷/g, "/").replace(/−/g, "-").replace(/\*\*/g, "^").replace(/(\d),(\d)/g, "$1.$2");
    const pattern = /\s*(?:(0x[0-9a-fA-F]+|0b[01]+|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)|([a-zA-Zπ]+\d*)|([-+*/%^()!√]))/y;
    let at = 0;
    while (at < source.length) {
        if (/^\s*$/.test(source.slice(at)))
            break;
        pattern.lastIndex = at;
        const m = pattern.exec(source);
        if (!m)
            throw new Error("Caractère inattendu : " + source.slice(at).trim()[0]);
        at = pattern.lastIndex;
        if (m[1] !== undefined)
            tokens.push({ kind: "number", value: Number(m[1]) });
        else if (m[2] !== undefined)
            tokens.push({ kind: "name", value: m[2].toLowerCase() });
        else
            tokens.push({ kind: m[3] });
    }
    return tokens;
}

function evaluate(text) {
    const tokens = tokenize(text);
    let at = 0;
    let depth = 0;
    const peek = () => at < tokens.length ? tokens[at].kind : "end";
    const expect = kind => {
        if (peek() !== kind)
            throw new Error(kind === ")" ? "Parenthèse non fermée" : "Expression incomplète");
        return tokens[at++];
    };

    function expression() {
        if (++depth > 200)
            throw new Error("Expression trop profonde");
        let value = term();
        while (peek() === "+" || peek() === "-")
            value = tokens[at++].kind === "+" ? value + term() : value - term();
        depth--;
        return value;
    }

    function term() {
        let value = unary();
        for (;;) {
            const kind = peek();
            if (kind === "*") {
                at++;
                value *= unary();
            } else if (kind === "/") {
                at++;
                const divisor = unary();
                if (divisor === 0)
                    throw new Error("Division par zéro");
                value /= divisor;
            } else if (kind === "%") {
                at++;
                // "15 % 4" is a modulo, "20 %" alone is a percentage.
                if (["number", "name", "(", "√"].includes(peek()))
                    value %= unary();
                else
                    value /= 100;
            } else if (kind === "(" || kind === "name" || kind === "√") {
                value *= unary();
            } else {
                return value;
            }
        }
    }

    function unary() {
        if (peek() === "-") {
            at++;
            return -unary();
        }
        if (peek() === "+") {
            at++;
            return unary();
        }
        const base = postfix();
        if (peek() === "^") {
            at++;
            return Math.pow(base, unary());
        }
        return base;
    }

    function postfix() {
        let value = atom();
        while (peek() === "!") {
            at++;
            if (value < 0 || value > 170 || !Number.isInteger(value))
                throw new Error("Factorielle impossible");
            let product = 1;
            for (let i = 2; i <= value; i++)
                product *= i;
            value = product;
        }
        return value;
    }

    function atom() {
        const kind = peek();
        if (kind === "number")
            return tokens[at++].value;
        if (kind === "(") {
            at++;
            const value = expression();
            expect(")");
            return value;
        }
        if (kind === "√") {
            at++;
            return Math.sqrt(postfix());
        }
        if (kind === "name") {
            const name = tokens[at++].value;
            if (Object.prototype.hasOwnProperty.call(CONSTANTS, name))
                return CONSTANTS[name];
            if (Object.prototype.hasOwnProperty.call(FUNCTIONS, name)) {
                expect("(");
                const value = expression();
                expect(")");
                return FUNCTIONS[name](value);
            }
            throw new Error("Nom inconnu : " + name);
        }
        throw new Error("Expression incomplète");
    }

    if (tokens.length === 0)
        throw new Error("Expression vide");
    const result = expression();
    if (at !== tokens.length)
        throw new Error("Expression mal formée");
    if (!Number.isFinite(result))
        throw new Error("Résultat non défini");
    return result;
}

function format(value) {
    const rounded = Number(value.toPrecision(12));
    if (Math.abs(rounded) >= 1e15 || (rounded !== 0 && Math.abs(rounded) < 1e-9))
        return rounded.toExponential().replace(".", ",");
    const parts = String(rounded).split(".");
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    return parts.join(",");
}

// Only treats text as a calculation when it has digits and an operator or a function call.
function looksLikeMath(text) {
    return /[\dπ)]/.test(text) && /[-+*/%^!√×÷]|\b(sqrt|racine|cbrt|abs|ln|log2?|exp|a?sin|a?cos|a?tan|floor|ceil|round|arrondi)\s*\(/.test(text) && !/[a-zA-Z]{3,}\s+[a-zA-Z]/.test(text);
}
