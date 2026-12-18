// Private PE compatibility study. Inputs, generated C and databases stay outside Git.
//@category BW
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.disassemble.Disassembler;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.symbol.RefType;

public class BWPrivatePass extends GhidraScript {
    private boolean normalize;
    private static String hash(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private record Row(String key, Address start, Address end, String label) {}
    private record Job(Row row, Function function, long decoded) {}

    // Additional edges are explicit in a separately verified region plan.
    // This does not change the original symbol inventory or the historical passes.
    private AddressSet decodeRegion(Disassembler dis, Row row, AddressSet range) throws Exception {
        String[] parts = row.label.split("\\|", -1);
        if (parts[0].startsWith("parts:")) {
            AddressSet islands = new AddressSet();
            for (String span : parts[0].substring(6).split(",")) {
                String[] pair = span.split("-", -1);
                if (pair.length!=2) throw new IOException("invalid interval");
                Address lo = toAddr(Long.parseLong(pair[0],16));
                Address hi = toAddr(Long.parseLong(pair[1],16)-1);
                if (lo.compareTo(hi)>0 || !range.contains(lo,hi) || islands.intersects(lo,hi))
                    throw new IOException("invalid code island");
                islands.add(lo,hi);
            }
            if (!islands.contains(row.start) || !islands.contains(row.end))
                throw new IOException("incomplete island plan");
            range.clear();
            range.add(islands);
        } else if (!parts[0].equals("body")) throw new IOException("invalid region plan");
        AddressSet result = new AddressSet(dis.disassemble(row.start, range, true));
        for (int i=1; i<parts.length; ++i) {
            String[] edge = parts[i].split(":", -1);
            if (edge.length != 2) throw new IOException("invalid computed edge");
            Address jump = toAddr(Long.parseLong(edge[0],16));
            if (!range.contains(jump)) throw new IOException("jump outside region");
            for (String t : edge[1].split(",")) {
                Address target = toAddr(Long.parseLong(t,16));
                if (!range.contains(target)) throw new IOException("edge outside region");
                result.add(dis.disassemble(target, range, true));
            }
        }
        for (int i=1; i<parts.length; ++i) {
            String[] edge = parts[i].split(":");
            Address jump = toAddr(Long.parseLong(edge[0],16));
            Instruction op = currentProgram.getListing().getInstructionAt(jump);
            if (op==null || !op.getFlowType().isComputed() || !op.getFlowType().isJump())
                throw new IOException("computed jump missing");
            for (String t : edge[1].split(",")) {
                Address target = toAddr(Long.parseLong(t,16));
                if (currentProgram.getListing().getInstructionAt(target)==null)
                    throw new IOException("unknown case target");
                op.addOperandReference(0, target, RefType.COMPUTED_JUMP, SourceType.ANALYSIS);
            }
        }
        return result;
    }

    private static String clean(String s) {
        return s == null ? "" : s.replaceAll("[\\p{Cntrl}]+", " ").strip();
    }

    private synchronized void record(PrintWriter w, Row row, String result, long decoded,
                                     String digest, String note) {
        w.printf("%s\t%s\t%d\t%s\t%s%n", row.key, result, decoded, digest, clean(note));
        w.flush();
        if (w.checkError()) throw new UncheckedIOException(new IOException("index write failed"));
    }

    private void worker(List<Job> jobs, AtomicInteger next, Path dest, PrintWriter out,
                        int seconds) throws Exception {
        DecompInterface dc = new DecompInterface();
        try {
            dc.setOptions(new DecompileOptions());
            if (normalize && !dc.setSimplificationStyle("normalize"))
                throw new IOException("normalization unavailable");
            dc.toggleCCode(true);
            dc.toggleSyntaxTree(false);
            if (!dc.openProgram(currentProgram)) throw new IOException(dc.getLastMessage());
            while (!monitor.isCancelled()) {
                int index = next.getAndIncrement();
                if (index >= jobs.size()) return;
                Job job = jobs.get(index);
                Row row = job.row;
                DecompileResults result = dc.decompileFunction(job.function, seconds, monitor);
                if (result == null || !result.decompileCompleted() || result.getDecompiledFunction() == null) {
                    record(out, row, "failed", job.decoded, "-", result == null ?
                        "missing result" : result.getErrorMessage());
                    continue;
                }
                String c = result.getDecompiledFunction().getC();
                String message = clean(result.getErrorMessage());
                if (c == null || c.isBlank() || !c.contains("{")) {
                    record(out, row, "empty", job.decoded, "-", message);
                    continue;
                }
                boolean warning = normalize || !message.isEmpty() || c.contains("WARNING") ||
                    c.contains("halt_baddata") || c.contains("unaff_") || c.contains("in_stack_");
                byte[] bytes = c.getBytes(StandardCharsets.UTF_8);
                Path file = dest.resolve(row.key.substring(0, 5)).resolve(row.key + ".c");
                Files.createDirectories(file.getParent());
                Files.write(file, bytes, StandardOpenOption.CREATE_NEW);
                record(out, row, warning ? "review" : "emitted", job.decoded, hash(bytes), message);
                if (index%2000==0) println("BW exported " + index + " of " + jobs.size());
            }
        } finally {
            dc.dispose();
        }
    }

    @Override public void run() throws Exception {
        String[] args = getScriptArgs();
        normalize = args.length == 8 && args[7].equals("normalize");
        boolean regions = args.length == 8 && args[7].equals("regions");
        if (args.length != 7 && !normalize && !regions) throw new IllegalArgumentException(
            "PLAN PLAN_SHA256 IMAGE_SHA256 OUT WORKERS SECONDS LIMIT [normalize|regions]");
        Path plan = Path.of(args[0]);
        if (!hash(Files.readAllBytes(plan)).equals(args[1]) ||
            !currentProgram.getExecutableSHA256().equalsIgnoreCase(args[2]))
            throw new IllegalArgumentException("profile or input mismatch");
        Path dest = Files.createDirectory(Path.of(args[3]));
        int threads = Integer.parseInt(args[4]), seconds = Integer.parseInt(args[5]);
        int limit = Integer.parseInt(args[6]);
        // Bound memory use for a shared workstation. Also cap the process
        // tree externally because the decompiler runs in a child process.
        if (threads!=1 || seconds<1 || seconds>60 || limit<0)
            throw new IllegalArgumentException("invalid analysis budget");
        List<Row> rows = new ArrayList<>();
        for (String line : Files.readAllLines(plan)) {
            String[] cols = line.split("\t",4);
            Address start = toAddr(Long.parseLong(cols[0],16));
            Address end = toAddr(Long.parseLong(cols[1],16)-1);
            if (start.compareTo(end)>0 || !currentProgram.getMemory().contains(start,end))
                throw new IllegalArgumentException("invalid function interval");
            rows.add(new Row(cols[0],start,end,cols[3]));
        }
        // Analyze the host interface first, then the remaining entry points.
        rows.sort(Comparator.comparingInt(r -> r.label.contains("@GScript@") ? 0 : 1));
        if (normalize) Collections.reverse(rows);
        if (limit!=0 && limit<rows.size()) rows=rows.subList(0,limit);
        FunctionManager manager = currentProgram.getFunctionManager();
        Disassembler dis = Disassembler.getDisassembler(currentProgram, monitor, null);
        List<Job> jobs = new ArrayList<>();
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(dest.resolve("index.tsv"),
                                               StandardOpenOption.CREATE_NEW))) {
            for (Row row : rows) {
                monitor.checkCancelled();
                AddressSet range = new AddressSet(row.start, row.end);
                AddressSetView decoded = regions ? decodeRegion(dis,row,range) :
                    dis.disassemble(row.start, range, true);
                if (regions && !range.hasSameAddresses(decoded)) {
                    record(out,row,"failed",decoded.getNumAddresses(),"-","region coverage mismatch");
                    continue;
                }
                if (currentProgram.getListing().getInstructionAt(row.start)==null) {
                    record(out,row,"no_instruction",0,"-","entry not decoded");
                    continue;
                }
                if (decoded.isEmpty()) decoded = new AddressSet(row.start);
                try {
                    Function f = manager.getFunctionAt(row.start);
                    if (f==null) f=manager.createFunction("fn_"+row.key, null, row.start,
                                                          decoded, SourceType.ANALYSIS);
                    if (f==null) throw new IOException("missing function");
                    jobs.add(new Job(row,f,decoded.getNumAddresses()));
                } catch (ghidra.program.database.function.OverlappingFunctionException e) {
                    record(out,row,"overlap",decoded.getNumAddresses(),"-",e.getMessage());
                }
                if (jobs.size()%5000==0) println("BW disassembled " + jobs.size());
            }
            println("BW functions ready " + jobs.size() + " of " + rows.size());
            ExecutorService pool = Executors.newFixedThreadPool(threads);
            try {
                AtomicInteger next = new AtomicInteger();
                List<Future<Void>> results = new ArrayList<>();
                for (int i=0;i<threads;i++) results.add(pool.submit(() -> {
                    worker(jobs,next,dest,out,seconds);
                    return null;
                }));
                for (Future<Void> result : results) result.get();
            } finally {
                pool.shutdownNow();
            }
        }
        monitor.checkCancelled();
        Files.writeString(dest.resolve("finished"), Integer.toString(rows.size()),
                          StandardOpenOption.CREATE_NEW);
        println("BW completed " + rows.size());
    }
}
