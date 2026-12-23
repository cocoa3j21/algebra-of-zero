<?php
// Probe for zero division in PHP. Warnings are captured instead of printed so the
// caller can tell "silent value" from "value plus warning".
// Output is one case per line: label TAB status TAB value
$lastError = null;
set_error_handler(function ($no, $msg) use (&$lastError) {
    $lastError = $msg;
    return true;
});

function fmt($value) {
    if (is_bool($value)) return $value ? "true" : "false";
    if (is_float($value)) {
        if (is_nan($value)) return "NAN";
        if (is_infinite($value)) return $value > 0 ? "INF" : "-INF";
    }
    return var_export($value, true);
}

function show($label, $body) {
    global $lastError;
    $lastError = null;
    try {
        $value = $body();
        echo $label, "\tvalue\t", fmt($value), "\t", $lastError === null ? "" : "warning: {$lastError}", "\n";
    } catch (Throwable $t) {
        echo $label, "\traise\t", get_class($t), ": ", $t->getMessage(), "\t\n";
    }
}

$i = 1; $z = 0; $f = 1.0; $zf = 0.0; $two = 2.0;
show("int 1/0", function () use ($i, $z) { return $i / $z; });
show("int 0/0", function () use ($z) { return $z / $z; });
show("float / int zero", function () use ($f, $z) { return $f / $z; });
show("float / float zero", function () use ($f, $zf) { return $f / $zf; });
show("0.0 / 0.0", function () use ($zf) { return $zf / $zf; });
show("(2.0/0)*0", function () use ($two, $z) { return ($two / $z) * $z; });
show("intdiv(1,0)", function () use ($i, $z) { return intdiv($i, $z); });
show("fdiv(1,0)", function () use ($i, $z) { return fdiv($i, $z); });
show("fdiv(0,0)", function () use ($z) { return fdiv($z, $z); });
show("1%0", function () use ($i, $z) { return $i % $z; });
show("INF+1", function () use ($i, $z) { return fdiv($i, $z) + 1; });
show("INF*0", function () use ($i, $z) { return fdiv($i, $z) * 0; });
show("NAN == NAN", function () { return NAN == NAN; });
show("INF == INF", function () use ($i, $z) { return fdiv($i, $z) === INF; });
echo "runtime\tvalue\t", PHP_VERSION, "\n";
