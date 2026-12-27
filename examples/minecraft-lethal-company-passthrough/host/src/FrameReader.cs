using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

namespace LethalCraft
{
	/// <summary>
	/// The guest's frame mapping: a Win32 named, pagefile-backed mapping the Minecraft Fabric mod creates
	/// with <c>CreateFileMappingW(INVALID_HANDLE_VALUE, ...)</c> under the name <c>Local\LethalCraftFrame</c>.
	///
	/// <p>Read through raw kernel32 P/Invoke (<c>OpenFileMappingW</c> + <c>MapViewOfFile</c>) rather than
	/// <c>MemoryMappedFile.OpenExisting</c>: Lethal Company's Mono runtime ships without
	/// System.IO.MemoryMappedFiles.dll (checked in the game's Managed folder), so that class does not
	/// exist in this process.
	///
	/// <p>Layout is fixed by docs/CONTRACT.md. Never change an offset here without bumping the version there.
	/// </summary>
	public sealed class FrameReader : IDisposable
	{
		public const uint Magic = 0x4646434C; // "LCFF" little-endian
		public const int Version = 1;
		public const int HeaderBytes = 4096;
		public const int SlotCount = 3;
		public const int SlotDescBytes = 128;
		public const int SlotDescBase = 256;
		public const int Layers = 3; // world colour, world depth, overlay

		private const uint FILE_MAP_READ = 0x0004;

		[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
		private static extern IntPtr OpenFileMappingW(uint dwDesiredAccess, bool bInheritHandle, string lpName);

		[DllImport("kernel32.dll", SetLastError = true)]
		private static extern IntPtr MapViewOfFile(IntPtr hFileMappingObject, uint dwDesiredAccess,
			uint dwFileOffsetHigh, uint dwFileOffsetLow, UIntPtr dwNumberOfBytesToMap);

		[DllImport("kernel32.dll", SetLastError = true)]
		private static extern bool UnmapViewOfFile(IntPtr lpBaseAddress);

		[DllImport("kernel32.dll", SetLastError = true)]
		private static extern bool CloseHandle(IntPtr hObject);

		[StructLayout(LayoutKind.Sequential)]
		private struct MEMORY_BASIC_INFORMATION
		{
			public IntPtr BaseAddress;
			public IntPtr AllocationBase;
			public uint AllocationProtect;
			public UIntPtr RegionSize;
			public uint State;
			public uint Protect;
			public uint Type;
		}

		[DllImport("kernel32.dll", SetLastError = true)]
		private static extern UIntPtr VirtualQuery(IntPtr lpAddress, out MEMORY_BASIC_INFORMATION lpBuffer, UIntPtr dwLength);

		private IntPtr _view;
		private readonly byte[] _scratch4 = new byte[4];
		private readonly byte[] _scratch8 = new byte[8];

		public string MapName { get; private set; }
		public long SlotStride { get; private set; }
		public long Capacity { get; private set; }
		public int MaxWidth { get; private set; }
		public int MaxHeight { get; private set; }
		public int GuestPid { get; private set; }
		public bool IsCompatible { get; private set; }

		/// <summary>One fully-read colour frame. Buffers are reused between calls.</summary>
		public sealed class Frame
		{
			public long Seq;
			public long GuestFrame;
			public long HostFrame;
			public int Width;
			public int Height;
			public float Near;
			public float Far;
			public float Fov;
			public uint Flags;
			public double CamX, CamY, CamZ;
			public float Yaw, Pitch, Roll;
			public bool FirstPerson;
			public long CaptureNanos;
			public long PublishNanos;
			/// <summary>Row-major RGBA8, bottom-up (OpenGL readback order), as glReadPixels returned it.</summary>
			public byte[] Colour;

			public bool DepthZeroToOne => (Flags & 1u) != 0u;
			public bool RowsBottomUp => (Flags & 2u) != 0u;
			public bool ReversedZ => (Flags & 4u) != 0u;
		}

		/// <summary>Counters for the diagnostics overlay and the log.</summary>
		public long Reads, Torn, Missed, WrongMagic;

		private FrameReader(IntPtr view, string mapName)
		{
			_view = view;
			MapName = mapName;
		}

		/// <summary>Open the guest's named mapping. Throws if absent (guest not running yet).</summary>
		public static FrameReader Open(string mapName)
		{
			IntPtr h = OpenFileMappingW(FILE_MAP_READ, false, mapName);
			if (h == IntPtr.Zero)
			{
				int err = Marshal.GetLastWin32Error();
				throw new IOException("mapping " + mapName + " could not be opened (Win32 error " + err +
					"; is the Minecraft mod running?)");
			}

			IntPtr view = MapViewOfFile(h, FILE_MAP_READ, 0, 0, UIntPtr.Zero);
			int mapErr = Marshal.GetLastWin32Error();
			CloseHandle(h);
			if (view == IntPtr.Zero)
			{
				throw new IOException("mapping " + mapName + " could not be mapped (Win32 error " + mapErr + ")");
			}

			var reader = new FrameReader(view, mapName);
			try
			{
				reader.ReadHeader();
			}
			catch
			{
				reader.Dispose();
				throw;
			}
			return reader;
		}

		private void ReadHeader()
		{
			var mbi = new MEMORY_BASIC_INFORMATION();
			if (VirtualQuery(_view, out mbi, (UIntPtr)Marshal.SizeOf(typeof(MEMORY_BASIC_INFORMATION))) == UIntPtr.Zero)
			{
				Capacity = 0;
			}
			else
			{
				Capacity = (long)mbi.RegionSize.ToUInt64();
			}

			long magic = (uint)Marshal.ReadInt32(_view, 0);
			int version = Marshal.ReadInt32(_view, 4);
			int slots = Marshal.ReadInt32(_view, 12);
			SlotStride = Marshal.ReadInt64(_view, 16);
			MaxWidth = Marshal.ReadInt32(_view, 24);
			MaxHeight = Marshal.ReadInt32(_view, 28);
			GuestPid = Marshal.ReadInt32(_view, 44);

			if (magic != (long)Magic || version != Version)
			{
				WrongMagic++;
				IsCompatible = false;
				LethalCraftPlugin.LogWarning($"frame mapping rejected: magic 0x{magic:X8} version {version} " +
					$"(expected 0x{Magic:X8} v{Version})");
				return;
			}

			if (MaxWidth <= 0 || MaxHeight <= 0 || MaxWidth > 16384 || MaxHeight > 16384)
			{
				WrongMagic++;
				IsCompatible = false;
				LethalCraftPlugin.LogWarning($"frame mapping rejected: bad max size {MaxWidth}x{MaxHeight}");
				return;
			}

			long maxLayer = (long)MaxWidth * MaxHeight * 4;
			long expected = HeaderBytes + SlotStride * SlotCount;
			if (slots != SlotCount || SlotStride < maxLayer * Layers || expected <= 0 || Capacity < expected)
			{
				WrongMagic++;
				IsCompatible = false;
				LethalCraftPlugin.LogWarning($"frame mapping rejected: slots {slots}, stride {SlotStride}, " +
					$"max {MaxWidth}x{MaxHeight}, capacity {Capacity} (need {expected})");
				return;
			}

			IsCompatible = true;
		}

		public long PublishCounter => Marshal.ReadInt64(_view, 32);

		public int LatestSlot => Marshal.ReadInt32(_view, 40);

		/// <summary>
		/// Read the newest complete slot's colour layer (and its metadata) into <paramref name="dest"/>.
		/// Returns false when the newest slot is empty, being written, or torn.
		/// </summary>
		public bool TryRead(Frame dest)
		{
			if (!IsCompatible || _view == IntPtr.Zero)
			{
				return false;
			}

			int slot = LatestSlot;
			if (slot < 0 || slot >= SlotCount)
			{
				Missed++;
				return false;
			}

			long desc = SlotDescBase + (long)SlotDescBytes * slot;
			long seq1 = Marshal.ReadInt64(_view, (int)desc);
			if ((seq1 & 1L) != 0L)
			{
				Torn++;
				return false;
			}

			int width = Marshal.ReadInt32(_view, (int)desc + 24);
			int height = Marshal.ReadInt32(_view, (int)desc + 28);
			if (width <= 0 || height <= 0 || width > MaxWidth || height > MaxHeight)
			{
				return false;
			}

			long layerBytes = (long)width * height * 4;
			if (layerBytes > (long)MaxWidth * MaxHeight * 4 || layerBytes > int.MaxValue)
			{
				return false;
			}

			long baseOffset = HeaderBytes + SlotStride * slot;
			if (baseOffset + layerBytes > Capacity)
			{
				return false;
			}

			if (dest.Colour == null || dest.Colour.Length != layerBytes)
			{
				dest.Colour = new byte[layerBytes];
			}

			Thread.MemoryBarrier();
			Marshal.Copy(IntPtr.Add(_view, (int)baseOffset), dest.Colour, 0, (int)layerBytes);

			// Metadata sits in the slot descriptor too: read it before the seqlock re-check.
			long guestFrame = Marshal.ReadInt64(_view, (int)desc + 8);
			long hostFrame = Marshal.ReadInt64(_view, (int)desc + 16);
			float near = ReadFloat(desc + 32);
			float far = ReadFloat(desc + 36);
			float fov = ReadFloat(desc + 40);
			uint flags = (uint)Marshal.ReadInt32(_view, (int)desc + 44);
			double camX = ReadDouble(desc + 48);
			double camY = ReadDouble(desc + 56);
			double camZ = ReadDouble(desc + 64);
			float yaw = ReadFloat(desc + 72);
			float pitch = ReadFloat(desc + 76);
			float roll = ReadFloat(desc + 80);
			bool firstPerson = Marshal.ReadInt32(_view, (int)desc + 84) != 0;
			long captureNanos = Marshal.ReadInt64(_view, (int)desc + 88);
			long publishNanos = Marshal.ReadInt64(_view, (int)desc + 96);

			Thread.MemoryBarrier();
			long seq2 = Marshal.ReadInt64(_view, (int)desc);
			if (seq1 != seq2)
			{
				Torn++;
				return false;
			}

			dest.Seq = seq1;
			dest.GuestFrame = guestFrame;
			dest.HostFrame = hostFrame;
			dest.Width = width;
			dest.Height = height;
			dest.Near = near;
			dest.Far = far;
			dest.Fov = fov;
			dest.Flags = flags;
			dest.CamX = camX;
			dest.CamY = camY;
			dest.CamZ = camZ;
			dest.Yaw = yaw;
			dest.Pitch = pitch;
			dest.Roll = roll;
			dest.FirstPerson = firstPerson;
			dest.CaptureNanos = captureNanos;
			dest.PublishNanos = publishNanos;
			Reads++;
			return true;
		}

		private float ReadFloat(long offset)
		{
			Marshal.Copy(IntPtr.Add(_view, (int)offset), _scratch4, 0, 4);
			return BitConverter.ToSingle(_scratch4, 0);
		}

		private double ReadDouble(long offset)
		{
			Marshal.Copy(IntPtr.Add(_view, (int)offset), _scratch8, 0, 8);
			return BitConverter.ToDouble(_scratch8, 0);
		}

		public void Dispose()
		{
			IntPtr v = _view;
			_view = IntPtr.Zero;
			IsCompatible = false;
			if (v != IntPtr.Zero)
			{
				try { UnmapViewOfFile(v); } catch { }
			}
		}
	}
}
