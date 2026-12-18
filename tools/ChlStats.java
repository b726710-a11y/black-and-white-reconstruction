import it.ld.bw.chl.model.*;
import java.io.*;
import java.util.EnumSet;

/** Aggregate counters only. No script output or execution. */
public final class ChlStats {
    private static Object section(CHLFile file, String getter, String field) throws Exception {
        // Version 7 exposes getters and version 8 exposes public fields.
        try {
            return CHLFile.class.getMethod(getter).invoke(file);
        } catch (NoSuchMethodException absent) {
            return CHLFile.class.getField(field).get(file);
        }
    }

    public static void main(String[] args) {
        PrintStream output = System.out;
        System.setOut(new PrintStream(OutputStream.nullOutputStream()));
        System.setErr(System.out);
        EnumSet<OPCode> ops = EnumSet.noneOf(OPCode.class);
        EnumSet<NativeFunction> natives = EnumSet.noneOf(NativeFunction.class);
        long scripts = 0, globals = 0, instructions = 0, calls = 0, notices = 0;
        int version = Integer.parseInt(args[0]);
        for (int i = 1; i < args.length; i++) {
            try {
                CHLFile file = new CHLFile();
                file.read(new File(args[i]));
                Header header = (Header) section(file, "getHeader", "header");
                if (header.getVersion() != version) throw new IOException();
                scripts += ((Scripts) section(file, "getScriptsSection", "scripts")).getItems().size();
                globals += ((GlobalVariables) section(file, "getGlobalVariables", "globalVars")).getNames().size();
                for (Instruction op : ((Code) section(file, "getCode", "code")).getItems()) {
                    instructions++;
                    ops.add(op.opcode);
                    if (op.opcode == OPCode.SYS) {
                        NativeFunction fn = NativeFunction.fromCode(op.intVal);
                        if (fn == NativeFunction.NONE) throw new IllegalArgumentException();
                        natives.add(fn);
                        calls++;
                    }
                }
                ByteArrayOutputStream messages = new ByteArrayOutputStream();
                boolean valid = file.validate(new PrintStream(messages));
                // The base utility returns false even for a missing control script alone.
                long missing = messages.toString().lines().filter(s -> s.startsWith("NOTICE: ")).count();
                if (messages.toString().lines().count() != missing || (!valid && missing == 0)) {
                    output.printf("ERROR %d validation%n", i);
                    System.exit(2);
                }
                notices += missing;
            } catch (Exception e) {
                Throwable cause = e;
                while (cause.getCause() != null) cause = cause.getCause();
                output.printf("ERROR %d %s%n", i, cause.getClass().getSimpleName());
                System.exit(2);
            }
        }
        output.printf("%d %d %d %d %d %d %d%n", scripts, globals, instructions, calls,
                      ops.size(), natives.size(), notices);
    }
}
