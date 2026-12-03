class_name CanonicalHash extends RefCounted

## Godot port of backend/app/core/hashing.py (Unified Contract v1.2.0).
##
## The Python service is the reference. Every rule below mirrors it:
## - hash basis: world_version, state_stage (default S1_POST_PLAYER_ACTION),
##   content_definitions, runtime_state, world_history; everything else excluded;
## - dict keys as strings, sorted by Unicode code point; arrays keep their order;
## - floats: Python round(x, 6) (exact half-even on the binary value); an integral
##   result is written as an integer, otherwise as Python's shortest repr;
## - NaN and +-Infinity are rejected;
## - json.dumps(ensure_ascii=False, separators=(",", ":")) string escaping;
## - UTF-8 bytes without BOM, digest "sha256:" + lowercase hex.
##
## Float handling never relies on String.num()/to_float() rounding: the exact
## decimal value of each double is computed with integer arithmetic.

const HASH_BASIS_FIELDS := ["world_version", "state_stage", "content_definitions", "runtime_state", "world_history"]
const DEFAULT_STATE_STAGE := "S1_POST_PLAYER_ACTION"
const HASH_PREFIX := "sha256:"
const INT64_MAX_TEXT := "9223372036854775807"

const _LIMB := 1000000
const _LIMB_DIGITS := 6


# --- public API --------------------------------------------------------------

## Canonical text of the hash basis of a WorldSnapshot-shaped Dictionary.
## Returns {"ok": bool, "text": String, "error": String}.
static func canonicalize_world_state(world: Dictionary) -> Dictionary:
	return canonical_json(hash_basis(world))


## Returns {"ok": bool, "hash": String, "text": String, "bytes": PackedByteArray, "error": String}.
static func compute_world_state_hash(world: Dictionary) -> Dictionary:
	var canon := canonicalize_world_state(world)
	if not canon.ok:
		return {"ok": false, "hash": "", "text": "", "bytes": PackedByteArray(), "error": canon.error}
	var data: PackedByteArray = canon.text.to_utf8_buffer()
	return {"ok": true, "hash": HASH_PREFIX + sha256_hex(data), "text": canon.text, "bytes": data, "error": ""}


static func verify_world_state_hash(world: Dictionary) -> bool:
	var claimed = world.get("state_hash")
	if typeof(claimed) != TYPE_STRING:
		return false
	var result := compute_world_state_hash(world)
	return result.ok and result.hash == claimed


static func hash_basis(world: Dictionary) -> Dictionary:
	return {
		"world_version": world.get("world_version"),
		"state_stage": world.get("state_stage", DEFAULT_STATE_STAGE),
		"content_definitions": world.get("content_definitions", {}),
		"runtime_state": world.get("runtime_state", {}),
		"world_history": world.get("world_history", {}),
	}


## Canonical JSON of any JSON-compatible value (numbers normalised as above).
static func canonical_json(value: Variant) -> Dictionary:
	var errors: Array = []
	var text := _write(value, true, errors, "$")
	if errors.size() > 0:
		return {"ok": false, "text": "", "error": str(errors[0])}
	return {"ok": true, "text": text, "error": ""}


## JSON text of the actual values (no 6-dp rounding): floats use Python repr,
## keys sorted by code point, compact separators. Used for exported artefacts.
static func plain_json(value: Variant) -> Dictionary:
	var errors: Array = []
	var text := _write(value, false, errors, "$")
	if errors.size() > 0:
		return {"ok": false, "text": "", "error": str(errors[0])}
	return {"ok": true, "text": text, "error": ""}


static func sha256_hex(data: PackedByteArray) -> String:
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(data)
	return ctx.finish().hex_encode()


## Python repr() of a finite float.
static func py_float_repr(x: float) -> String:
	if is_nan(x) or is_inf(x):
		return ""
	if x == 0.0:
		return "-0.0" if _sign_bit(x) else "0.0"
	var sd := _shortest_digits(absf(x))
	return ("-" if x < 0.0 else "") + _format_repr(sd[0], sd[1])


## Canonical form of a float: Python round(x, 6), int if integral, else repr.
static func canonical_float(x: float) -> Dictionary:
	if is_nan(x) or is_inf(x):
		return {"ok": false, "text": "", "error": "non-finite number cannot be canonicalised"}
	var negative := x < 0.0
	var exact := _exact_decimal(absf(x))  # [digits, k] value = digits * 10^-k
	var n := _round_scaled_half_even(exact[0], exact[1], 6)  # |x| * 10^6, rounded
	n = _strip_leading_zeros(n)
	if n == "0":
		return {"ok": true, "text": "0", "error": ""}
	var sign := "-" if negative else ""
	if n.ends_with("000000"):
		return {"ok": true, "text": sign + n.substr(0, n.length() - 6), "error": ""}
	var digits := _strip_trailing_zeros(n)
	var decpt := n.length() - 6
	if digits.length() <= 15:
		return {"ok": true, "text": sign + _format_repr(digits, decpt), "error": ""}
	# More than 15 significant digits: Python's round() returns the double
	# nearest to the rounded decimal, whose shortest repr may be shorter.
	var w := _nearest_double(n, -6, absf(x))
	var sd := _shortest_digits(w)
	return {"ok": true, "text": sign + _format_repr(sd[0], sd[1]), "error": ""}


# --- JSON reader that preserves integer literals -------------------------------

## Parses JSON text like Python's json.loads: integer literals become int (int64;
## larger values fail explicitly), other numbers become the correctly rounded
## double, strings/objects/arrays as usual. NaN/Infinity literals are rejected.
## Returns {"ok": bool, "value": Variant, "error": String}.
static func parse_json(text: String) -> Dictionary:
	var state := {"s": text, "i": 0, "error": ""}
	_skip_ws(state)
	var value = _read_value(state)
	if state.error == "":
		_skip_ws(state)
		if state.i != text.length():
			state.error = "trailing data at offset %d" % state.i
	if state.error != "":
		return {"ok": false, "value": null, "error": state.error}
	return {"ok": true, "value": value, "error": ""}


static func _skip_ws(st: Dictionary) -> void:
	var s: String = st.s
	while st.i < s.length():
		var c := s.unicode_at(st.i)
		if c == 0x20 or c == 0x09 or c == 0x0A or c == 0x0D:
			st.i += 1
		else:
			break


static func _read_value(st: Dictionary) -> Variant:
	var s: String = st.s
	if st.i >= s.length():
		st.error = "unexpected end of input"
		return null
	var c := s[st.i]
	if c == "{":
		return _read_object(st)
	if c == "[":
		return _read_array(st)
	if c == "\"":
		return _read_string(st)
	if s.substr(st.i, 4) == "true":
		st.i += 4
		return true
	if s.substr(st.i, 5) == "false":
		st.i += 5
		return false
	if s.substr(st.i, 4) == "null":
		st.i += 4
		return null
	if c == "-" or (c >= "0" and c <= "9"):
		return _read_number(st)
	st.error = "unexpected character '%s' at offset %d" % [c, st.i]
	return null


static func _read_object(st: Dictionary) -> Variant:
	var out := {}
	st.i += 1
	_skip_ws(st)
	if st.i < st.s.length() and st.s[st.i] == "}":
		st.i += 1
		return out
	while st.error == "":
		_skip_ws(st)
		if st.i >= st.s.length() or st.s[st.i] != "\"":
			st.error = "expected object key at offset %d" % st.i
			return null
		var key = _read_string(st)
		if st.error != "":
			return null
		_skip_ws(st)
		if st.i >= st.s.length() or st.s[st.i] != ":":
			st.error = "expected ':' at offset %d" % st.i
			return null
		st.i += 1
		_skip_ws(st)
		var value = _read_value(st)
		if st.error != "":
			return null
		out[key] = value
		_skip_ws(st)
		if st.i < st.s.length() and st.s[st.i] == ",":
			st.i += 1
			continue
		if st.i < st.s.length() and st.s[st.i] == "}":
			st.i += 1
			return out
		st.error = "expected ',' or '}' at offset %d" % st.i
	return null


static func _read_array(st: Dictionary) -> Variant:
	var out := []
	st.i += 1
	_skip_ws(st)
	if st.i < st.s.length() and st.s[st.i] == "]":
		st.i += 1
		return out
	while st.error == "":
		_skip_ws(st)
		var value = _read_value(st)
		if st.error != "":
			return null
		out.append(value)
		_skip_ws(st)
		if st.i < st.s.length() and st.s[st.i] == ",":
			st.i += 1
			continue
		if st.i < st.s.length() and st.s[st.i] == "]":
			st.i += 1
			return out
		st.error = "expected ',' or ']' at offset %d" % st.i
	return null


static func _read_string(st: Dictionary) -> Variant:
	var s: String = st.s
	st.i += 1
	var parts := PackedStringArray()
	var start: int = st.i
	while st.i < s.length():
		var c := s.unicode_at(st.i)
		if c == 0x22:
			parts.append(s.substr(start, st.i - start))
			st.i += 1
			return "".join(parts)
		if c < 0x20:
			st.error = "unescaped control character at offset %d" % st.i
			return null
		if c == 0x5C:
			parts.append(s.substr(start, st.i - start))
			if st.i + 1 >= s.length():
				break
			var e := s[st.i + 1]
			st.i += 2
			match e:
				"\"": parts.append("\"")
				"\\": parts.append("\\")
				"/": parts.append("/")
				"b": parts.append(char(0x08))
				"f": parts.append(char(0x0C))
				"n": parts.append("\n")
				"r": parts.append("\r")
				"t": parts.append("\t")
				"u":
					var cp := _read_hex4(st)
					if st.error != "":
						return null
					if cp >= 0xD800 and cp <= 0xDBFF and s.substr(st.i, 2) == "\\u":
						st.i += 2
						var low := _read_hex4(st)
						if st.error != "":
							return null
						if low >= 0xDC00 and low <= 0xDFFF:
							cp = 0x10000 + ((cp - 0xD800) << 10) + (low - 0xDC00)
						else:
							st.error = "unpaired surrogate escape"
							return null
					elif cp >= 0xD800 and cp <= 0xDFFF:
						st.error = "unpaired surrogate escape"
						return null
					if cp == 0:
						st.error = "NUL_CHARACTER_UNSUPPORTED: Godot strings cannot hold U+0000 (offset %d)" % st.i
						return null
					parts.append(char(cp))
				_:
					st.error = "invalid escape at offset %d" % (st.i - 1)
					return null
			start = st.i
			continue
		st.i += 1
	st.error = "unterminated string"
	return null


static func _read_hex4(st: Dictionary) -> int:
	var h: String = st.s.substr(st.i, 4)
	if h.length() != 4 or not h.is_valid_hex_number(false):
		st.error = "invalid \\u escape at offset %d" % st.i
		return 0
	st.i += 4
	return h.hex_to_int()


static func _read_number(st: Dictionary) -> Variant:
	var s: String = st.s
	var start: int = st.i
	var re := RegEx.create_from_string("-?(0|[1-9][0-9]*)(\\.[0-9]+)?([eE][+-]?[0-9]+)?")
	var m := re.search(s, start)
	if m == null or m.get_start() != start:
		st.error = "invalid number at offset %d" % start
		return null
	var lit := m.get_string()
	st.i = start + lit.length()
	var negative := lit.begins_with("-")
	var body := lit.substr(1) if negative else lit
	if m.get_string(2) == "" and m.get_string(3) == "":
		var digits := _strip_leading_zeros(body)
		if digits.length() > 19 or (digits.length() == 19 and digits > INT64_MAX_TEXT):
			if not (negative and digits == "9223372036854775808"):
				st.error = "INTEGER_OUT_OF_INT64_RANGE: %s cannot be represented exactly in Godot" % lit
				return null
			return -9223372036854775807 - 1
		var v := digits.to_int()
		return -v if negative else v
	# Decimal mantissa C and exponent q such that |value| = C * 10^q.
	var int_part := m.get_string(1)
	var frac := m.get_string(2).substr(1) if m.get_string(2) != "" else ""
	var q := -frac.length()
	if m.get_string(3) != "":
		q += m.get_string(3).substr(1).to_int()
	var c := _strip_leading_zeros(int_part + frac)
	var value := 0.0
	if c != "0":
		value = _nearest_double(c, q, absf(body.to_float()))
	return -value if negative else value


# --- serialisation -------------------------------------------------------------

static func _write(v: Variant, normalize: bool, errors: Array, path: String) -> String:
	if errors.size() > 0:
		return ""
	match typeof(v):
		TYPE_NIL:
			return "null"
		TYPE_BOOL:
			return "true" if v else "false"
		TYPE_INT:
			return str(v)
		TYPE_FLOAT:
			if is_nan(v) or is_inf(v):
				errors.append("non-finite number at %s cannot be canonicalised" % path)
				return ""
			if normalize:
				return canonical_float(v).text
			return py_float_repr(v)
		TYPE_STRING, TYPE_STRING_NAME:
			return escape_string(str(v))
		TYPE_ARRAY, TYPE_PACKED_INT32_ARRAY, TYPE_PACKED_INT64_ARRAY, TYPE_PACKED_FLOAT32_ARRAY, \
		TYPE_PACKED_FLOAT64_ARRAY, TYPE_PACKED_STRING_ARRAY:
			var parts := PackedStringArray()
			var index := 0
			for item in v:
				parts.append(_write(item, normalize, errors, "%s[%d]" % [path, index]))
				index += 1
			return "[" + ",".join(parts) + "]"
		TYPE_DICTIONARY:
			var by_key := {}
			for k in v:
				var ks: String
				match typeof(k):
					TYPE_STRING, TYPE_STRING_NAME:
						ks = str(k)
					TYPE_INT:
						ks = str(k)
					_:
						errors.append("unsupported key type %s at %s" % [type_string(typeof(k)), path])
						return ""
				if by_key.has(ks):
					errors.append("duplicate key '%s' after string conversion at %s" % [ks, path])
					return ""
				by_key[ks] = v[k]
			var keys: Array = by_key.keys()
			keys.sort_custom(codepoint_less)
			var parts := PackedStringArray()
			for ks in keys:
				parts.append(escape_string(ks) + ":" + _write(by_key[ks], normalize, errors, path + "." + ks))
			return "{" + ",".join(parts) + "}"
		_:
			errors.append("unsupported type %s at %s in canonical payload" % [type_string(typeof(v)), path])
			return ""


static func codepoint_less(a: String, b: String) -> bool:
	var n := mini(a.length(), b.length())
	for i in n:
		var ca := a.unicode_at(i)
		var cb := b.unicode_at(i)
		if ca != cb:
			return ca < cb
	return a.length() < b.length()


## json.dumps(ensure_ascii=False) string encoding.
static func escape_string(s: String) -> String:
	var out := PackedStringArray()
	out.append("\"")
	var start := 0
	for i in s.length():
		var c := s.unicode_at(i)
		var rep := ""
		if c == 0x22:
			rep = "\\\""
		elif c == 0x5C:
			rep = "\\\\"
		elif c == 0x0A:
			rep = "\\n"
		elif c == 0x0D:
			rep = "\\r"
		elif c == 0x09:
			rep = "\\t"
		elif c == 0x08:
			rep = "\\b"
		elif c == 0x0C:
			rep = "\\f"
		elif c < 0x20:
			rep = "\\u%04x" % c
		else:
			continue
		out.append(s.substr(start, i - start))
		out.append(rep)
		start = i + 1
	out.append(s.substr(start))
	out.append("\"")
	return "".join(out)


# --- exact float arithmetic ------------------------------------------------------

static func _sign_bit(x: float) -> bool:
	var b := PackedByteArray()
	b.resize(8)
	b.encode_double(0, x)
	return (b[7] & 0x80) != 0


## [m, e, exp_bits] with |x| = m * 2^e, m the full 53-bit significand (no stripping).
static func _decompose(x: float) -> Array:
	var b := PackedByteArray()
	b.resize(8)
	b.encode_double(0, absf(x))
	var bits := b.decode_s64(0)
	var exp_bits := (bits >> 52) & 0x7FF
	var frac := bits & ((1 << 52) - 1)
	if exp_bits == 0:
		return [frac, -1074, 0]
	return [frac | (1 << 52), exp_bits - 1075, exp_bits]


static func _from_bits(bits: int) -> float:
	var b := PackedByteArray()
	b.resize(8)
	b.encode_s64(0, bits)
	return b.decode_double(0)


static func _bits(x: float) -> int:
	var b := PackedByteArray()
	b.resize(8)
	b.encode_double(0, x)
	return b.decode_s64(0)


## Exact decimal of a non-negative finite double: [digits, k], value = digits * 10^-k.
static func _exact_decimal(x: float) -> Array:
	if x == 0.0:
		return ["0", 0]
	var d := _decompose(x)
	var m: int = d[0]
	var e: int = d[1]
	while m > 0 and (m & 1) == 0 and e < 0:
		m >>= 1
		e += 1
	if e >= 0:
		return [_big_str(_big_mul_pow(_big(m), 2, e)), 0]
	# m / 2^k == m * 5^k / 10^k
	return [_big_str(_big_mul_pow(_big(m), 5, -e)), -e]


## round(digits * 10^-k * 10^places) with ties to even, as a digit string.
static func _round_scaled_half_even(digits: String, k: int, places: int) -> String:
	if k <= places:
		return digits + "0".repeat(places - k)
	var cut := k - places
	var padded := digits
	if padded.length() <= cut:
		padded = "0".repeat(cut - padded.length() + 1) + padded
	var head := padded.substr(0, padded.length() - cut)
	var tail := padded.substr(padded.length() - cut)
	var first := tail.unicode_at(0) - 48
	var rest_nonzero := tail.substr(1).replace("0", "") != ""
	var up := first > 5 or (first == 5 and rest_nonzero) or (first == 5 and not rest_nonzero and (head.unicode_at(head.length() - 1) - 48) % 2 == 1)
	return _dec_increment(head) if up else head


static func _dec_increment(s: String) -> String:
	var chars := s.to_utf8_buffer()
	var i := chars.size() - 1
	while i >= 0:
		if chars[i] == 57:
			chars[i] = 48
			i -= 1
		else:
			chars[i] += 1
			return chars.get_string_from_utf8()
	return "1" + chars.get_string_from_utf8()


static func _strip_leading_zeros(s: String) -> String:
	var i := 0
	while i < s.length() - 1 and s[i] == "0":
		i += 1
	return s.substr(i)


static func _strip_trailing_zeros(s: String) -> String:
	var i := s.length()
	while i > 1 and s[i - 1] == "0":
		i -= 1
	return s.substr(0, i)


## Python repr layout for significant digits and decimal point position
## (value = 0.<digits> * 10^decpt): fixed when -4 < decpt <= 16, else exponent.
static func _format_repr(digits: String, decpt: int) -> String:
	if decpt > -4 and decpt <= 16:
		if decpt <= 0:
			return "0." + "0".repeat(-decpt) + digits
		if decpt >= digits.length():
			return digits + "0".repeat(decpt - digits.length()) + ".0"
		return digits.substr(0, decpt) + "." + digits.substr(decpt)
	var exp := decpt - 1
	var mant := digits[0]
	if digits.length() > 1:
		mant += "." + digits.substr(1)
	var exp_text := str(absi(exp))
	if exp_text.length() < 2:
		exp_text = "0" + exp_text
	return mant + "e" + ("-" if exp < 0 else "+") + exp_text


## Compare C * 10^q with B * 2^f exactly (C digit string, B non-negative int). -1/0/1.
static func _cmp_dec_dyadic(c: String, q: int, b: int, f: int) -> int:
	var left := _big_from_str(c)
	var right := _big(b)
	if q >= 0:
		left = _big_mul_pow(left, 10, q)
	else:
		right = _big_mul_pow(right, 10, -q)
	if f >= 0:
		right = _big_mul_pow(right, 2, f)
	else:
		left = _big_mul_pow(left, 2, -f)
	return _big_cmp(left, right)


## Rounding interval of positive finite w: [lo_num, lo_exp, hi_num, hi_exp, even],
## value interval (lo_num * 2^lo_exp, hi_num * 2^hi_exp).
static func _interval(w: float) -> Array:
	var d := _decompose(w)
	var m: int = d[0]
	var e: int = d[1]
	var lower_tight: bool = m == (1 << 52) and d[2] > 1
	var lo_num := 4 * m - 1 if lower_tight else 2 * m - 1
	var lo_exp := e - 2 if lower_tight else e - 1
	return [lo_num, lo_exp, 2 * m + 1, e - 1, (m & 1) == 0]


## Correctly rounded (ties-to-even) double nearest to C * 10^q, starting from approx.
static func _nearest_double(c: String, q: int, approx: float) -> float:
	var w := approx
	if is_inf(w):
		w = _from_bits(0x7FEFFFFFFFFFFFFF)
	elif w <= 0.0 or is_nan(w):
		w = _from_bits(1)
	for _guard in 64:
		var iv := _interval(w)
		var even: bool = iv[4]
		var vs_hi := _cmp_dec_dyadic(c, q, iv[2], iv[3])
		if vs_hi > 0 or (vs_hi == 0 and not even):
			w = _from_bits(_bits(w) + 1)
			if is_inf(w):
				return INF
			continue
		var vs_lo := _cmp_dec_dyadic(c, q, iv[0], iv[1])
		if vs_lo < 0 or (vs_lo == 0 and not even):
			if _bits(w) <= 1:
				return 0.0 if vs_lo < 0 and _cmp_dec_dyadic(c, q, 1, -1075) <= 0 else w
			w = _from_bits(_bits(w) - 1)
			continue
		return w
	return w


## Shortest round-trip significant digits of positive finite w: [digits, decpt].
static func _shortest_digits(w: float) -> Array:
	var exact := _exact_decimal(w)
	var full := _strip_leading_zeros(exact[0])
	var decpt: int = full.length() - int(exact[1])
	var iv := _interval(w)
	var even: bool = iv[4]
	for p in range(1, 18):
		var cand: String
		var cand_decpt := decpt
		if full.length() <= p:
			cand = full
		else:
			cand = _round_scaled_half_even(full, full.length() - p, 0)
			if cand.length() > p:
				cand = cand.substr(0, p)
				cand_decpt += 1
		var q := cand_decpt - cand.length()
		var vs_lo := _cmp_dec_dyadic(cand, q, iv[0], iv[1])
		var vs_hi := _cmp_dec_dyadic(cand, q, iv[2], iv[3])
		var inside := (vs_lo > 0 or (vs_lo == 0 and even)) and (vs_hi < 0 or (vs_hi == 0 and even))
		if inside:
			return [_strip_trailing_zeros(cand), cand_decpt]
	return [_strip_trailing_zeros(full.substr(0, 17)), decpt]


# --- minimal non-negative big integers (little-endian base 10^6 limbs) ---------

static func _big(n: int) -> Array:
	var out := []
	if n == 0:
		return [0]
	while n > 0:
		out.append(n % _LIMB)
		n /= _LIMB
	return out


static func _big_from_str(s: String) -> Array:
	var out := []
	var i := s.length()
	while i > 0:
		var start := maxi(0, i - _LIMB_DIGITS)
		out.append(s.substr(start, i - start).to_int())
		i = start
	return _big_trim(out)


static func _big_trim(a: Array) -> Array:
	while a.size() > 1 and a[a.size() - 1] == 0:
		a.pop_back()
	return a


static func _big_mul_small(a: Array, s: int) -> Array:
	var out := []
	var carry := 0
	for limb in a:
		var p: int = limb * s + carry
		out.append(p % _LIMB)
		carry = p / _LIMB
	while carry > 0:
		out.append(carry % _LIMB)
		carry /= _LIMB
	return _big_trim(out)


static func _big_mul_pow(a: Array, base: int, exp: int) -> Array:
	var step_exp := 29 if base == 2 else (12 if base == 5 else 9)
	var step := int(pow(base, step_exp))
	var out := a
	var left := exp
	while left >= step_exp:
		out = _big_mul_small(out, step)
		left -= step_exp
	if left > 0:
		out = _big_mul_small(out, int(pow(base, left)))
	return out


static func _big_cmp(a: Array, b: Array) -> int:
	if a.size() != b.size():
		return -1 if a.size() < b.size() else 1
	for i in range(a.size() - 1, -1, -1):
		if a[i] != b[i]:
			return -1 if a[i] < b[i] else 1
	return 0


static func _big_str(a: Array) -> String:
	var parts := PackedStringArray()
	parts.append(str(a[a.size() - 1]))
	for i in range(a.size() - 2, -1, -1):
		parts.append("%06d" % a[i])
	return "".join(parts)
