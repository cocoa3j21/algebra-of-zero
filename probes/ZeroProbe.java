// Probe for zero division in Java. Kept to ASCII so javac's default source
// encoding on Windows (MS932) cannot break the build.
// Output is one case per line: label TAB status TAB value
import java.math.BigDecimal;

public class ZeroProbe {
    interface Body { String run(); }

    static void show(String label, Body body) {
        try {
            System.out.println(label + "\tvalue\t" + body.run());
        } catch (Throwable t) {
            String msg = t.getMessage();
            System.out.println(label + "\traise\t" + t.getClass().getSimpleName()
                    + (msg == null ? "" : ": " + msg));
        }
    }

    public static void main(String[] args) {
        final int a = 1, b = 0, c = 2;
        final double da = 1.0, db = 0.0, dc = 2.0;

        show("int 1/0", () -> String.valueOf(a / b));
        show("int 0/0", () -> String.valueOf(b / b));
        show("int 2%0", () -> String.valueOf(c % b));
        show("Math.floorDiv(2,0)", () -> String.valueOf(Math.floorDiv(c, b)));
        show("double 1.0/0.0", () -> String.valueOf(da / db));
        show("double 0.0/0.0", () -> String.valueOf(db / db));
        show("double (2.0/0.0)*0.0", () -> String.valueOf((dc / db) * db));
        show("double Infinity+1.0", () -> String.valueOf(da / db + 1.0));
        show("NaN == NaN", () -> String.valueOf(Double.NaN == Double.NaN));
        show("Infinity == Infinity", () -> String.valueOf((da / db) == Double.POSITIVE_INFINITY));
        show("BigDecimal 1/0", () -> new BigDecimal("1").divide(BigDecimal.ZERO).toString());
        show("BigDecimal 0/0", () -> BigDecimal.ZERO.divide(BigDecimal.ZERO).toString());
        System.out.println("runtime\tvalue\t" + System.getProperty("java.version"));
    }
}
