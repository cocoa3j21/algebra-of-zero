// Probe for zero division in .NET (compiled with csc.exe from the framework).
// Messages are localised, so stdout is forced to UTF-8 before anything is written.
// Output is one case per line: label TAB status TAB value
using System;
using System.Globalization;

class ZeroProbe
{
    delegate object Body();

    static void Show(string label, Body body)
    {
        try
        {
            object value = body();
            if (value is double)
            {
                double d = (double)value;
                string text;
                if (double.IsNaN(d)) text = "NaN";
                else if (double.IsPositiveInfinity(d)) text = "Infinity";
                else if (double.IsNegativeInfinity(d)) text = "-Infinity";
                else text = d.ToString(CultureInfo.InvariantCulture);
                Console.WriteLine(label + "\tvalue\t" + text);
            }
            else if (value is bool)
            {
                Console.WriteLine(label + "\tvalue\t" + ((bool)value ? "true" : "false"));
            }
            else
            {
                Console.WriteLine(label + "\tvalue\t" + Convert.ToString(value, CultureInfo.InvariantCulture));
            }
        }
        catch (Exception e)
        {
            Console.WriteLine(label + "\traise\t" + e.GetType().Name + ": " + e.Message);
        }
    }

    static void Main()
    {
        Console.OutputEncoding = System.Text.Encoding.UTF8;
        int a = 1, b = 0, c = 2;
        double da = 1.0, db = 0.0, dc = 2.0;
        decimal ma = 1m, mb = 0m;

        Show("int 1/0", delegate { return a / b; });
        Show("int 0/0", delegate { return b / b; });
        Show("int 2%0", delegate { return c % b; });
        Show("double 1.0/0.0", delegate { return da / db; });
        Show("double 0.0/0.0", delegate { return db / db; });
        Show("double (2.0/0.0)*0.0", delegate { return (dc / db) * db; });
        Show("double Infinity+1.0", delegate { return da / db + 1.0; });
        Show("NaN == NaN", delegate { return double.NaN == double.NaN; });
        Show("inf == inf", delegate { return da / db == double.PositiveInfinity; });
        Show("decimal 1m/0m", delegate { return ma / mb; });
        Show("decimal 0m/0m", delegate { return mb / mb; });
        Console.WriteLine("runtime\tvalue\t" + Environment.Version.ToString());
    }
}
