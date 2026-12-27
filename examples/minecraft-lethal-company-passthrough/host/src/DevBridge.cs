using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using BepInEx;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace LethalCraft
{
	/// <summary>
	/// Test oracle for agents and developers. Off unless <c>dev.enabled</c> exists next to the plugin DLL
	/// (BepInEx\plugins\LethalCraft\). Write lines to <c>dev_commands.txt</c>; they run in order and results go
	/// to <c>dev_log.txt</c>. Screenshots go to <c>shots\</c>.
	///
	/// <p>Ported from the Outer Wilds passthrough example's DevBridge (the part that matters: the command file is
	/// appended to and tracked by byte offset, never deleted or truncated, so no line is lost or run twice).
	/// </summary>
	public sealed class DevBridge : MonoBehaviour
	{
		private static string s_logPath;
		private HostRuntime _rt;
		private string _cmdPath;
		private string _shotsDir;
		private readonly Queue<string> _queue = new Queue<string>();
		private bool _running;
		/// <summary>Byte offset of the next unread command line in dev_commands.txt.</summary>
		private long _offset;
		private long _polls;
		private long _preCullRuns;
		private bool _reported;
		private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

		public void Init(HostRuntime rt)
		{
			_rt = rt;
		}

		/// <summary>
		/// Folder holding the plugin DLL and the dev files. BepInEx loads the DLL with Assembly.LoadFile so
		/// Location is set, but the Paths fallback is checked first for dev.enabled: either may be the real one.
		/// </summary>
		public static string ModFolder()
		{
			string fromAssembly = null;
			try
			{
				fromAssembly = Path.GetDirectoryName(typeof(LethalCraftPlugin).Assembly.Location);
			}
			catch
			{
			}

			var fromPaths = Path.Combine(Paths.PluginPath, "LethalCraft");
			foreach (var c in new[] { fromAssembly, fromPaths })
			{
				try
				{
					if (!string.IsNullOrEmpty(c) && File.Exists(Path.Combine(c, "dev.enabled"))) return c;
				}
				catch
				{
				}
			}

			return !string.IsNullOrEmpty(fromAssembly) ? fromAssembly : fromPaths;
		}

		private void Start()
		{
			var folder = ModFolder();
			LethalCraftPlugin.LogInfo("dev bridge: folder '" + folder + "', assembly '" +
				(typeof(LethalCraftPlugin).Assembly.Location ?? "") + "', plugin path '" + Paths.PluginPath + "'");
			if (!File.Exists(Path.Combine(folder, "dev.enabled")))
			{
				LethalCraftPlugin.LogInfo("dev bridge: dev.enabled not found, disabled");
				enabled = false;
				return;
			}

			_cmdPath = Path.Combine(folder, "dev_commands.txt");
			_shotsDir = Path.Combine(folder, "shots");
			s_logPath = Path.Combine(folder, "dev_log.txt");
			Directory.CreateDirectory(_shotsDir);
			try
			{
				_offset = File.Exists(_cmdPath) ? new FileInfo(_cmdPath).Length : 0;
			}
			catch (IOException)
			{
				_offset = 0;
			}

			// No method on a MonoBehaviour may be named OnPreCull(Camera): Unity also treats that name as
			// the parameterless magic message and logs "Script error: OnPreCull ... may not have any parameters".
			Camera.onPreCull -= HandlePreCull;
			Camera.onPreCull += HandlePreCull;
			Append("dev bridge on (folder " + folder + ")");
			LethalCraftPlugin.LogInfo("dev bridge on (log " + s_logPath + ")");
		}

		private void OnDestroy()
		{
			Camera.onPreCull -= HandlePreCull;
		}

		private void HandlePreCull(Camera cam)
		{
			_preCullRuns++;
			Poll();
			if (!_reported)
			{
				_reported = true;
				Append($"state: activeSelf={gameObject.activeSelf} activeInHierarchy={gameObject.activeInHierarchy} " +
					$"enabled={enabled} scene='{gameObject.scene.name}' frame={Time.frameCount}");
			}
		}

		public static void Append(string line)
		{
			if (s_logPath == null) return;
			try
			{
				File.AppendAllText(s_logPath, $"[{DateTime.Now:HH:mm:ss.fff} f{Time.frameCount}] {line}\n");
			}
			catch (IOException)
			{
			}
		}

		public void Poll()
		{
			_polls++;
			try
			{
				if (_cmdPath != null && File.Exists(_cmdPath))
				{
					using (var stream = new FileStream(_cmdPath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
					{
						long length = stream.Length;
						if (length > _offset)
						{
							stream.Seek(_offset, SeekOrigin.Begin);
							// leaveOpen: StreamReader.Dispose() closes the underlying stream, and stream.Length is
							// read after the reader is done (ObjectDisposedException flood otherwise).
							using (var reader = new StreamReader(stream, System.Text.Encoding.UTF8, false, 1024, leaveOpen: true))
							{
								string l;
								while ((l = reader.ReadLine()) != null)
								{
									if (!string.IsNullOrWhiteSpace(l) && !l.TrimStart().StartsWith("#"))
									{
										_queue.Enqueue(l.Trim());
									}
								}
							}
							_offset = length;
						}
					}
				}
			}
			catch (Exception)
			{
				// The command file is written from outside the process: a transient sharing/IO failure is
				// retried next frame, and this runs every frame so it must never throw.
			}

			if (!_running && _queue.Count > 0)
			{
				StartCoroutine(Run());
			}
		}

		private IEnumerator Run()
		{
			_running = true;
			while (_queue.Count > 0)
			{
				string line = _queue.Dequeue();
				string[] a = line.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
				Append("> " + line);
				if (a.Length == 0)
				{
					continue;
				}

				if (a[0] == "wait")
				{
					yield return new WaitForSecondsRealtime(F(a, 1, 1f));
					continue;
				}

				if (a[0] == "waitfor")
				{
					string cond = a.Length > 1 ? a[1] : "";
					float timeout = F(a, 2, 60f);
					float until = Time.realtimeSinceStartup + timeout;
					while (!Condition(cond) && Time.realtimeSinceStartup < until)
					{
						yield return null;
					}
					Append($"waitfor {cond}: {Condition(cond)}");
					continue;
				}

				try
				{
					Exec(a);
				}
				catch (Exception e)
				{
					Append("ERROR " + e);
				}

				yield return null;
			}

			_running = false;
		}

		private static float F(string[] a, int i, float def)
		{
			return a.Length > i ? float.Parse(a[i], Inv) : def;
		}

		private bool Condition(string what)
		{
			switch (what)
			{
				case "ingame":
					return HostBridge.PlayerCamera() != null;
				case "guest":
					return _rt != null && _rt.Link != null && _rt.Link.Connected;
				case "frames":
					return _rt != null && _rt.Compositor != null && _rt.Compositor.FrameReads > 0;
				case "live":
					return _rt != null && _rt.Compositor != null && _rt.Compositor.Live;
				default:
					return false;
			}
		}

		private void Exec(string[] a)
		{
			var bridge = _rt != null ? _rt.Bridge : null;
			var comp = _rt != null ? _rt.Compositor : null;
			var link = _rt != null ? _rt.Link : null;
			switch (a[0])
			{
				case "shot":
				{
					string name = a.Length > 1 ? a[1] : "shot";
					string path = Path.Combine(_shotsDir, name + ".png");
					ScreenCapture.CaptureScreenshot(path);
					Append("screenshot " + path);
					break;
				}
				case "dump":
				case "state":
				{
					Append("host: " + (bridge != null ? bridge.Pose() : "no bridge"));
					Append("guest: " + (comp != null ? comp.Status() : "no compositor"));
					Append($"link: connected {(link != null && link.Connected)} sent {link?.Sent} recv {link?.Received} " +
						$"errors {link?.Errors} shm {link?.GuestShm} pid {link?.GuestPid}");
					if (comp != null && comp.Reader != null)
					{
						Append($"reader: reads {comp.Reader.Reads} torn {comp.Reader.Torn} missed {comp.Reader.Missed} " +
							$"wrongMagic {comp.Reader.WrongMagic} publish {comp.Reader.PublishCounter} slot {comp.Reader.LatestSlot} " +
							$"max {comp.Reader.MaxWidth}x{comp.Reader.MaxHeight} stride {comp.Reader.SlotStride} capacity {comp.Reader.Capacity}");
					}
					else
					{
						Append("reader: not open");
					}

					var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
					Camera cam = HostBridge.PlayerCamera();
					Append($"unity: timeScale {Time.timeScale:F2} frame {Time.frameCount} scene '{scene.name}' " +
						$"camera {(cam != null ? "'" + cam.name + "' tag " + cam.tag + " enabled " + cam.enabled + " fov " + cam.fieldOfView.ToString("F1", Inv) : "none")} " +
						$"holding {(bridge != null && bridge.Holding)} polls {_polls} preCull {_preCullRuns}");
					break;
				}
				case "overlay":
				{
					if (comp == null) break;
					if (a.Length == 1 || a[1] == "center")
					{
						comp.Mode = Compositor.DisplayMode.Overlay;
						comp.SetOverlay(0f, 0f, 0f, 0f);
					}
					else if (a[1] == "full")
					{
						comp.Mode = Compositor.DisplayMode.Overlay;
						comp.SetOverlay(0f, 0f, Screen.width, Screen.height);
					}
					else if (a[1] == "off")
					{
						comp.Mode = Compositor.DisplayMode.Off;
					}
					else if (a.Length >= 5)
					{
						comp.Mode = Compositor.DisplayMode.Overlay;
						comp.SetOverlay(F(a, 1, 0f), F(a, 2, 0f), F(a, 3, 0f), F(a, 4, 0f));
					}

					Append("overlay -> " + comp.Status());
					break;
				}
				case "quad":
				case "screen":
				{
					if (comp == null) break;
					comp.Mode = Compositor.DisplayMode.Quad;
					Append("quad -> " + comp.Status());
					break;
				}
				case "off":
				{
					if (comp == null) break;
					comp.Mode = Compositor.DisplayMode.Off;
					Append("composite off");
					break;
				}
				case "place":
				{
					bool ok = comp != null && comp.PlaceInFront(F(a, 1, 6f));
					Append("place -> " + (ok ? comp.Status() : "no player camera"));
					break;
				}
				case "at":
				{
					if (comp != null && a.Length >= 4)
					{
						comp.ScreenPosition = new Vector3(F(a, 1, 0f), F(a, 2, 0f), F(a, 3, 0f));
						comp.ScreenNormal = a.Length >= 7
							? new Vector3(F(a, 4, 0f), F(a, 5, 0f), F(a, 6, 1f)).normalized
							: Vector3.back;
					}

					Append("at -> " + (comp != null ? comp.ScreenPosition.ToString("F2") + " normal " + comp.ScreenNormal.ToString("F2") : "no compositor"));
					break;
				}
				case "size":
				{
					if (comp != null)
					{
						comp.ScreenWidth = F(a, 1, 3.2f);
						comp.ScreenHeight = F(a, 2, 1.8f);
					}

					Append($"size {comp?.ScreenWidth:F2}x{comp?.ScreenHeight:F2}");
					break;
				}
				case "cmd":
				{
					if (a.Length < 2) break;
					string c = string.Join(" ", a, 1, a.Length - 1);
					link?.Send(new JObject { ["t"] = "cmd", ["c"] = c });
					Append("cmd sent: " + c);
					break;
				}
				case "pin":
				{
					if (a.Length < 5 || a[1] == "off")
					{
						link?.Send(new JObject { ["t"] = "pin" });
						Append("pin cleared");
					}
					else
					{
						var p = new JArray(F(a, 1, 0f), F(a, 2, 0f), F(a, 3, 0f), F(a, 4, 0f), F(a, 5, 0f), F(a, 6, 70f));
						link?.Send(new JObject { ["t"] = "pin", ["p"] = p });
						Append("pin sent " + p.ToString(Newtonsoft.Json.Formatting.None));
					}
					break;
				}
				case "hold":
				case "oracle":
				{
					bool on = a.Length > 1 && (a[1] == "on" || a[1] == "true");
					bridge?.SetHold(on);
					Append($"hold {(bridge != null && bridge.Holding ? "on" : "off")}");
					break;
				}
				case "shaders":
				{
					Append(Compositor.ShaderDump());
					break;
				}
				case "mats":
				{
					Append(comp != null ? comp.MaterialDump() : "no compositor");
					break;
				}
				case "clonemat":
				{
					string which = a.Length > 1 ? a[1] : "auto";
					bool raw = a.Length > 2 && a[2] == "raw";
					bool ok = comp != null && comp.CloneGameMaterial(which, raw);
					Append("clonemat " + which + (raw ? " raw" : "") + " -> " + (ok ? comp.Status() : "failed"));
					break;
				}
				case "matprops":
				{
					Append(comp != null ? comp.MaterialPropsDump() : "no compositor");
					break;
				}
				case "setf":
				{
					if (comp != null && a.Length >= 3)
					{
						bool ok = comp.SetQuadFloat(a[1], F(a, 2, 0f));
						Append($"setf {a[1]} {a[2]} -> {ok}");
					}
					break;
				}
				case "setc":
				{
					if (comp != null && a.Length >= 5)
					{
						var c = new Color(F(a, 2, 0f), F(a, 3, 0f), F(a, 4, 0f), a.Length >= 6 ? F(a, 5, 1f) : 1f);
						bool ok = comp.SetQuadColor(a[1], c);
						Append($"setc {a[1]} ({c.r}, {c.g}, {c.b}, {c.a}) -> {ok}");
					}
					break;
				}
				case "qshader":
				{
					string name = a.Length > 1 ? a[1] : "";
					bool ok = comp != null && comp.SetQuadShader(name);
					Append($"qshader {name} -> {ok} {(ok ? comp.Status() : "")}".TrimEnd());
					break;
				}
				default:
					Append("unknown command " + a[0]);
					break;
			}
		}
	}
}
