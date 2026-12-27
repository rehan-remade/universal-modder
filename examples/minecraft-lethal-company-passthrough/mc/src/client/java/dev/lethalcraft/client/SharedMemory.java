package dev.lethalcraft.client;

import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.charset.StandardCharsets;

/**
 * A named, pagefile-backed Win32 file mapping: other processes open it by name, and nothing touches
 * the disk.
 *
 * <p>Adapted from the GTA V example's Win32 mapping (Java FFM {@code CreateFileMappingW} +
 * {@code MapViewOfFile}), proven there between the Java guest and a native Windows host. Here both
 * processes are native Windows: the Fabric mod (JDK 25 FFM) creates it and the Lethal Company
 * BepInEx plugin (C# {@code MemoryMappedFile.OpenExisting}) reads it.
 */
final class SharedMemory {
	private static final int PAGE_READWRITE = 0x04;
	private static final int FILE_MAP_ALL_ACCESS = 0xF001F;
	final MemorySegment segment;

	private SharedMemory(final MemorySegment segment) {
		this.segment = segment;
	}

	/** Create or open the named mapping {@code name} (e.g. {@code Local\\LethalCraftFrame}) at {@code size} bytes. */
	static SharedMemory create(final String name, final long size) throws Throwable {
		Linker linker = Linker.nativeLinker();
		SymbolLookup kernel32 = SymbolLookup.libraryLookup("kernel32", Arena.global());
		MethodHandle createFileMapping = linker.downcallHandle(
			kernel32.find("CreateFileMappingW").orElseThrow(),
			FunctionDescriptor.of(
				ValueLayout.ADDRESS, ValueLayout.ADDRESS, ValueLayout.ADDRESS, ValueLayout.JAVA_INT,
				ValueLayout.JAVA_INT, ValueLayout.JAVA_INT, ValueLayout.ADDRESS
			)
		);
		MethodHandle mapViewOfFile = linker.downcallHandle(
			kernel32.find("MapViewOfFile").orElseThrow(),
			FunctionDescriptor.of(ValueLayout.ADDRESS, ValueLayout.ADDRESS, ValueLayout.JAVA_INT,
				ValueLayout.JAVA_INT, ValueLayout.JAVA_INT, ValueLayout.JAVA_LONG)
		);
		MemorySegment wideName = Arena.global().allocateFrom(ValueLayout.JAVA_BYTE,
			(name + "\0").getBytes(StandardCharsets.UTF_16LE));
		MemorySegment invalidHandle = MemorySegment.ofAddress(-1L);
		MemorySegment handle = (MemorySegment) createFileMapping.invoke(
			invalidHandle, MemorySegment.NULL, PAGE_READWRITE, (int) (size >>> 32), (int) size, wideName
		);
		if (handle.address() == 0L) {
			throw new IllegalStateException("CreateFileMappingW failed for " + name);
		}

		MemorySegment view = (MemorySegment) mapViewOfFile.invoke(handle, FILE_MAP_ALL_ACCESS, 0, 0, size);
		if (view.address() == 0L) {
			throw new IllegalStateException("MapViewOfFile failed for " + name);
		}

		return new SharedMemory(view.reinterpret(size));
	}
}
