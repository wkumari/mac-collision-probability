import math

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# Input limits. These match the sliders in the UI (templates/index.html).
BITS_MIN, BITS_MAX = 1, 48
STATIONS_MIN, STATIONS_MAX = 2, 100_000

CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])


def collision_probability(bits, stations):
    """Probability that at least two of `stations` random `bits`-bit values collide.

    Exact birthday-problem formula, p = 1 - (1 - 1/N)^(k(k-1)/2) with N = 2^bits,
    computed as -expm1(pairs * log1p(-1/N)) so it stays accurate when p is tiny.
    static/js/app.js uses the same formula.
    """
    pairs = stations * (stations - 1) / 2.0
    return -math.expm1(pairs * math.log1p(-1.0 / 2**bits))


def _int_field(data, name, default, lo, hi):
    value = data.get(name, default)
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        raise ValueError(f"{name} must be an integer")
    value = int(value)
    if not lo <= value <= hi:
        raise ValueError(f"{name} must be between {lo} and {hi}")
    return value


@app.after_request
def set_security_headers(response):
    response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


@app.route("/")
def main_page():
    return render_template("index.html")


@app.route("/calculate", methods=["POST"])
def calculate():
    """
    Optional API endpoint in case someone wants to query the probability via API.
    Primarily, the calculations are done client-side.
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    try:
        bits = _int_field(data, "bits", 32, BITS_MIN, BITS_MAX)
        stations = _int_field(data, "stations", 2000, STATIONS_MIN, STATIONS_MAX)
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 400

    prob = collision_probability(bits, stations)
    return jsonify({
        "bits": bits,
        "stations": stations,
        "probability": prob,
        "one_in": 1.0 / prob,
    })


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=8082)
