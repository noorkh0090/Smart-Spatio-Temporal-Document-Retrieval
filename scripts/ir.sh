_reuters_cli="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/ir.py"
ir() {
    command python3 "$_reuters_cli" "$@"
}
