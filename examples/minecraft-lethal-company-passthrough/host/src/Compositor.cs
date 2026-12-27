using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;

namespace LethalCraft
{
	/// <summary>
	/// Shows the guest's picture inside Lethal Company.
	///
	/// <p>Reads the newest frame from the Win32 mapping (<see cref="FrameReader"/>) and paints it in one of two
	/// ways (docs/CONTRACT.md):
	/// <list type="bullet">
	/// <item><see cref="DisplayMode.Overlay"/>: an IMGUI rectangle over the host's picture (first proof; works
	/// with any render pipeline).</item>
	/// <item><see cref="DisplayMode.Quad"/>: a surface mesh in the world carrying the guest frame, drawn by
	/// Lethal Company's own HDRP pipeline so its depth test lets world geometry in front of it occlude the
	/// picture.</item>
	/// </list>
	/// The guest's depth layer is read from the mapping (FrameReader) but is not consumed yet: occlusion on this
	/// slice is the host's own depth buffer.
	/// </summary>
	public sealed class Compositor : MonoBehaviour
	{
		public const string DefaultShmName = "Local\\LethalCraftFrame";

		public enum DisplayMode
		{
			Off,
			Overlay,
			Quad
		}

		public HostLink Link;
		public FrameReader Reader;
		public string ShmName = DefaultShmName;

		public DisplayMode Mode = DisplayMode.Overlay;

		/// <summary>IMGUI overlay rectangle in pixels (top-left origin). Zero size = centred default.</summary>
		public Rect OverlayRect = new Rect(0, 0, 0, 0);

		/// <summary>Where the world quad sits. <see cref="ScreenNormal"/> points toward the viewer.</summary>
		public Vector3 ScreenPosition;
		public Vector3 ScreenNormal = Vector3.back;
		public float ScreenWidth = 3.2f;
		public float ScreenHeight = 1.8f;

		public long FrameReads;
		public long FrameMisses;
		public long LastGuestFrame;

		private static readonly string[] ShaderCandidates = { "HDRP/Unlit", "HDRP/Lit" };
		private static readonly string[] TextureProps = { "_UnlitColorMap", "_BaseColorMap", "_MainTex", "_EmissiveColorMap" };
		private static readonly string[] ColorProps = { "_UnlitColor", "_BaseColor", "_Color" };

		private readonly FrameReader.Frame _frame = new FrameReader.Frame();
		private Texture2D _texture;
		private float _lastNewFrameAt = -999f;
		private long _lastSeq = -1;
		private float _nextOpenAttempt;
		private string _lastOpenError;
		private MeshRenderer _quadRenderer;
		private Material _quadMat;
		private string _quadTexProp;
		private string _quadColorProp;
		private string _quadSource = "none";

		public void Init(HostLink link)
		{
			Link = link;
			if (!string.IsNullOrEmpty(link?.GuestShm)) ShmName = link.GuestShm;
		}

		/// <summary>Dispose and forget the mapping (guest restarted / announced a different name).</summary>
		public void ResetReader()
		{
			var r = Reader;
			Reader = null;
			try { r?.Dispose(); } catch { }
			_nextOpenAttempt = 0f;
			_lastOpenError = null;
		}

		public void DisposeReader()
		{
			ResetReader();
		}

		/// <summary>Longest time since a new guest frame was read, milliseconds (-1 if none yet).</summary>
		public long LastNewFrameAgeMs
		{
			get
			{
				if (_lastNewFrameAt < 0f) return -1;
				return (long)((Time.realtimeSinceStartup - _lastNewFrameAt) * 1000f);
			}
		}

		/// <summary>True when a fresh guest frame is on hand and the composite should be visible.</summary>
		public bool Live => Mode != DisplayMode.Off && Link != null && Link.Connected && _texture != null
			&& (Time.realtimeSinceStartup - _lastNewFrameAt) < 1.0f;

		private bool EnsureReader()
		{
			if (Reader != null) return Reader.IsCompatible;
			float now = Time.realtimeSinceStartup;
			if (now < _nextOpenAttempt) return false;
			_nextOpenAttempt = now + 1f;
			if (Link != null && !string.IsNullOrEmpty(Link.GuestShm)) ShmName = Link.GuestShm;
			try
			{
				Reader = FrameReader.Open(ShmName);
				if (!Reader.IsCompatible)
				{
					Reader.Dispose();
					Reader = null;
					return false;
				}

				_lastOpenError = null;
				LethalCraftPlugin.LogInfo($"frame mapping {ShmName} open: max {Reader.MaxWidth}x{Reader.MaxHeight}, pid {Reader.GuestPid}");
				return true;
			}
			catch (Exception e)
			{
				if (e.Message != _lastOpenError)
				{
					_lastOpenError = e.Message;
					LethalCraftPlugin.LogInfo("frame mapping not open: " + e.Message);
				}
				return false;
			}
		}

		/// <summary>Read the newest guest frame into the texture (game thread, once per frame).</summary>
		public void Pull()
		{
			if (Link == null || !Link.Connected)
			{
				return;
			}

			if (Reader == null && !EnsureReader())
			{
				return;
			}

			if (!Reader.TryRead(_frame))
			{
				FrameMisses++;
				return;
			}

			FrameReads++;
			LastGuestFrame = _frame.GuestFrame;
			if (_texture == null || _texture.width != _frame.Width || _texture.height != _frame.Height)
			{
				if (_texture != null) Destroy(_texture);
				_texture = new Texture2D(_frame.Width, _frame.Height, TextureFormat.RGBA32, false)
				{
					name = "lethalcraft_guest_frame",
					wrapMode = TextureWrapMode.Clamp,
					filterMode = FilterMode.Bilinear
				};
				if (_quadMat != null && !string.IsNullOrEmpty(_quadTexProp))
				{
					_quadMat.SetTexture(_quadTexProp, _texture);
				}
				LethalCraftPlugin.LogInfo($"guest frame texture {_frame.Width}x{_frame.Height} flags 0x{_frame.Flags:X} " +
					$"near {_frame.Near:F3} far {_frame.Far:F0} fov {_frame.Fov:F1}");
			}

			_texture.LoadRawTextureData(_frame.Colour);
			_texture.Apply(false, false);
			if (_frame.Seq != _lastSeq)
			{
				_lastSeq = _frame.Seq;
				_lastNewFrameAt = Time.realtimeSinceStartup;
			}
		}

		private void Update()
		{
			Pull();
			UpdateQuad();
		}

		private void OnGUI()
		{
			if (Mode != DisplayMode.Overlay || !Live || _texture == null)
			{
				return;
			}

			Rect r = OverlayRect;
			if (r.width <= 0f || r.height <= 0f)
			{
				float w = Screen.width * 0.6f;
				float h = w * _texture.height / _texture.width;
				if (h > Screen.height * 0.8f)
				{
					h = Screen.height * 0.8f;
					w = h * _texture.width / _texture.height;
				}
				r = new Rect((Screen.width - w) * 0.5f, (Screen.height - h) * 0.5f, w, h);
			}

			int prevDepth = GUI.depth;
			GUI.depth = -1000;
			GUI.DrawTexture(r, _texture, ScaleMode.StretchToFill, false);
			GUI.depth = prevDepth;
		}

		// --- world quad -----------------------------------------------------------------------------

		private static Mesh QuadMesh()
		{
			var m = new Mesh { name = "LethalCraftScreenQuad" };
			m.vertices = new[]
			{
				new Vector3(-0.5f, -0.5f, 0f), new Vector3(0.5f, -0.5f, 0f),
				new Vector3(0.5f, 0.5f, 0f), new Vector3(-0.5f, 0.5f, 0f)
			};
			m.uv = new[] { new Vector2(0f, 0f), new Vector2(1f, 0f), new Vector2(1f, 1f), new Vector2(0f, 1f) };
			// Clockwise seen from +Z, so the front face is the side ScreenNormal points toward.
			m.triangles = new[] { 0, 1, 2, 0, 2, 3 };
			m.RecalculateNormals();
			m.RecalculateBounds();
			return m;
		}

		private void UpdateQuad()
		{
			bool on = Mode == DisplayMode.Quad && Live && ScreenNormal.sqrMagnitude > 1e-8f;
			if (!on)
			{
				if (_quadRenderer != null && _quadRenderer.enabled) _quadRenderer.enabled = false;
				return;
			}

			if (_quadRenderer == null) EnsureQuad();
			if (_quadRenderer == null || _quadMat == null)
			{
				return;
			}

			if (!string.IsNullOrEmpty(_quadTexProp) && _quadMat.GetTexture(_quadTexProp) != _texture)
			{
				_quadMat.SetTexture(_quadTexProp, _texture);
			}

			_quadRenderer.transform.SetPositionAndRotation(ScreenPosition, Quaternion.LookRotation(ScreenNormal, Vector3.up));
			_quadRenderer.transform.localScale = new Vector3(ScreenWidth, ScreenHeight, 1f);
			if (!_quadRenderer.enabled) _quadRenderer.enabled = true;
		}

		private void EnsureQuad()
		{
			var go = new GameObject("LethalCraftScreen");
			go.transform.SetParent(transform, false);
			go.AddComponent<MeshFilter>().sharedMesh = QuadMesh();
			_quadRenderer = go.AddComponent<MeshRenderer>();
			_quadRenderer.shadowCastingMode = ShadowCastingMode.Off;
			_quadRenderer.receiveShadows = false;
			_quadRenderer.lightProbeUsage = LightProbeUsage.Off;
			_quadRenderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
			_quadRenderer.enabled = false;

			if (!BuildQuadMaterial())
			{
				LethalCraftPlugin.LogWarning("compositor: no HDRP shader found for the quad; trying to clone a game material");
				CloneGameMaterial("auto");
			}

			if (_quadMat != null) _quadRenderer.sharedMaterial = _quadMat;
		}

		private bool BuildQuadMaterial()
		{
			foreach (var name in ShaderCandidates)
			{
				Shader sh = Shader.Find(name);
				if (sh == null)
				{
					LethalCraftPlugin.LogInfo("compositor: shader not found: " + name);
					continue;
				}

				var m = new Material(sh) { name = "LethalCraftScreenMaterial" };
				if (AdoptMaterial(m, "shader:" + name)) return true;
				Destroy(m);
			}

			return false;
		}

		/// <summary>Make <paramref name="m"/> the quad material: pick its texture/color properties and log what it is.</summary>
		private bool AdoptMaterial(Material m, string source, bool resetColorAndCull = true)
		{
			string[] props = m.GetTexturePropertyNames();
			string texProp = null;
			foreach (var want in TextureProps)
			{
				if (Array.IndexOf(props, want) >= 0) { texProp = want; break; }
			}
			if (texProp == null && props.Length > 0) texProp = props[0];
			if (texProp == null)
			{
				LethalCraftPlugin.LogInfo($"compositor: material {source} (shader '{m.shader?.name}') has no texture properties");
				return false;
			}

			string colorProp = null;
			for (int i = 0; i < ColorProps.Length; i++)
			{
				if (m.HasProperty(ColorProps[i])) { colorProp = ColorProps[i]; break; }
			}
			if (colorProp != null && resetColorAndCull)
			{
				// HDRP post-processing (exposure + tonemapping of the dark ship interior) over-brightens an
				// unlit texture fed at white: measured against the raw IMGUI overlay in the same pose,
				// sky (184,211,255) came out as (240,244,252). 0.75 brings it back to (182,206,242).
				bool hdrp = m.shader != null && m.shader.name.StartsWith("HDRP/", StringComparison.OrdinalIgnoreCase);
				m.SetColor(colorProp, hdrp ? new Color(0.75f, 0.75f, 0.75f, 1f) : Color.white);
			}
			// Render both faces if the material exposes a cull mode; harmless when it doesn't.
			if (resetColorAndCull && m.HasProperty("_CullMode")) m.SetFloat("_CullMode", 0f);

			_quadTexProp = texProp;
			_quadColorProp = colorProp;
			m.SetTexture(texProp, _texture);
			Material old = _quadMat;
			_quadMat = m;
			_quadSource = source;
			if (old != null && old != m) Destroy(old);

			LethalCraftPlugin.LogInfo($"compositor: quad material from {source}: shader '{m.shader?.name}', texture '{texProp}', " +
				$"color '{colorProp ?? "(none)"}', queue {m.renderQueue}, texture properties [{string.Join(", ", props)}]");
			return true;
		}

		/// <summary>Try cloning a material that already displays a texture in Lethal Company's world (map screen / TV).</summary>
		public bool CloneGameMaterial(string which, bool raw = false)
		{
			Material src = null;
			string label = which;
			try
			{
				if (which == "map" || which == "auto")
				{
					var sr = StartOfRound.Instance;
					if (sr != null && sr.mapScreen != null && sr.mapScreen.onScreenMat != null)
					{
						src = sr.mapScreen.onScreenMat;
						label = "mapScreen.onScreenMat";
					}
				}

				if (src == null && (which == "tv" || which == "auto"))
				{
					var tv = FindObjectOfType<TVScript>();
					if (tv != null && tv.tvMesh != null && tv.tvMesh.sharedMaterial != null)
					{
						src = tv.tvMesh.sharedMaterial;
						label = "TVScript.tvMesh.sharedMaterial";
					}
				}
			}
			catch (Exception e)
			{
				LethalCraftPlugin.LogWarning("compositor: could not read game material: " + e.Message);
			}

			if (src == null)
			{
				LethalCraftPlugin.LogWarning($"compositor: no game material found for '{which}'");
				return false;
			}

			var clone = new Material(src) { name = "LethalCraftScreenMaterial(" + label + ")" };
			if (!AdoptMaterial(clone, "clone:" + label + " [" + (src.shader != null ? src.shader.name : "?") + "]" + (raw ? " raw" : ""), !raw))
			{
				Destroy(clone);
				return false;
			}

			if (_quadRenderer != null) _quadRenderer.sharedMaterial = _quadMat;
			return true;
		}

		/// <summary>Place the picture in front of the player camera (dev placement).</summary>
		public bool PlaceInFront(float distance = 6f)
		{
			Camera cam = HostBridge.PlayerCamera();
			if (cam == null) return false;
			Transform t = cam.transform;
			ScreenPosition = t.position + t.forward * distance;
			ScreenNormal = -t.forward;
			LethalCraftPlugin.LogInfo($"compositor: screen placed at {ScreenPosition} facing {ScreenNormal}");
			return true;
		}

		public void SetOverlay(float x, float y, float w, float h)
		{
			OverlayRect = new Rect(x, y, w, h);
		}

		public string Status()
		{
			var sb = new StringBuilder();
			sb.Append("mode ").Append(Mode)
				.Append(", live ").Append(Live)
				.Append(", connected ").Append(Link != null && Link.Connected)
				.Append(", frames ").Append(FrameReads)
				.Append(", misses ").Append(FrameMisses)
				.Append(", guest frame ").Append(LastGuestFrame);
			if (_texture != null) sb.Append(", texture ").Append(_texture.width).Append('x').Append(_texture.height);
			sb.Append(", new frame age ").Append(LastNewFrameAgeMs).Append(" ms");
			if (Mode == DisplayMode.Quad)
			{
				sb.Append(", quad source ").Append(_quadSource)
					.Append(", pos ").Append(ScreenPosition.ToString("F2"))
					.Append(", normal ").Append(ScreenNormal.ToString("F2"))
					.Append(", size ").Append(ScreenWidth.ToString("F2")).Append('x').Append(ScreenHeight.ToString("F2"));
			}
			if (Mode == DisplayMode.Overlay)
			{
				sb.Append(", overlay rect ").Append(OverlayRect.ToString("F0"));
			}
			return sb.ToString();
		}

		public static string ShaderDump()
		{
			var sb = new StringBuilder();
			sb.Append("candidates:");
			foreach (var n in new[] { "HDRP/Unlit", "HDRP/Lit", "UI/Default", "Sprites/Default", "Standard", "Unlit/Texture", "Unlit/Color" })
			{
				Shader s = Shader.Find(n);
				sb.Append(' ').Append(n).Append('=').Append(s != null ? "yes" : "no");
			}
			sb.Append('\n');

			Shader[] all = Resources.FindObjectsOfTypeAll<Shader>();
			var names = new List<string>();
			foreach (var s in all)
			{
				if (s != null && !string.IsNullOrEmpty(s.name)) names.Add(s.name);
			}
			names.Sort(StringComparer.Ordinal);
			sb.Append("loaded shaders (").Append(names.Count).Append("):\n  ").Append(string.Join("\n  ", names));
			return sb.ToString();
		}

		public string MaterialDump()
		{
			var sb = new StringBuilder();
			try
			{
				var sr = StartOfRound.Instance;
				if (sr != null && sr.mapScreen != null)
				{
					DumpMat(sb, "mapScreen.onScreenMat", sr.mapScreen.onScreenMat);
					DumpMat(sb, "mapScreen.offScreenMat", sr.mapScreen.offScreenMat);
				}
				else
				{
					sb.Append("mapScreen: none (StartOfRound null or mapScreen null)\n");
				}

				var tv = FindObjectOfType<TVScript>();
				if (tv != null)
				{
					if (tv.tvMesh != null) DumpMat(sb, "tv.tvMesh.sharedMaterial", tv.tvMesh.sharedMaterial);
					DumpMat(sb, "tv.tvOnMaterial", tv.tvOnMaterial);
					DumpMat(sb, "tv.tvOffMaterial", tv.tvOffMaterial);
				}
				else
				{
					sb.Append("TVScript: none in loaded scenes\n");
				}
			}
			catch (Exception e)
			{
				sb.Append("mats error: ").Append(e);
			}
			return sb.ToString();
		}

		private static void DumpMat(StringBuilder sb, string label, Material m)
		{
			if (m == null)
			{
				sb.Append(label).Append(": null\n");
				return;
			}
			sb.Append(label).Append(": '").Append(m.name).Append("' shader '")
				.Append(m.shader != null ? m.shader.name : "null").Append("' queue ").Append(m.renderQueue)
				.Append(" textures [").Append(string.Join(", ", m.GetTexturePropertyNames())).Append("]\n");
		}

		/// <summary>Dump every shader property of the current quad material with its live value.</summary>
		public string MaterialPropsDump()
		{
			var sb = new StringBuilder();
			if (_quadMat == null)
			{
				sb.Append("quad material: none (mode ").Append(Mode).Append(", source ").Append(_quadSource).Append(")\n");
				return sb.ToString();
			}

			Shader sh = _quadMat.shader;
			sb.Append("quad material '").Append(_quadMat.name).Append("' shader '").Append(sh != null ? sh.name : "null")
				.Append("' source ").Append(_quadSource).Append(" queue ").Append(_quadMat.renderQueue)
				.Append(" passCount ").Append(_quadMat.passCount).Append('\n');
			sb.Append("  colorProp '").Append(_quadColorProp ?? "(none)").Append("' texProp '").Append(_quadTexProp ?? "(none)").Append("'\n");
			int n = sh != null ? sh.GetPropertyCount() : 0;
			for (int i = 0; i < n; i++)
			{
				string pn = sh.GetPropertyName(i);
				ShaderPropertyType t = sh.GetPropertyType(i);
				string val = "(missing)";
				try
				{
					if (_quadMat.HasProperty(pn))
					{
						if (t == ShaderPropertyType.Float || t == ShaderPropertyType.Range)
						{
							val = _quadMat.GetFloat(pn).ToString("0.####", CultureInfo.InvariantCulture);
						}
						else if (t == ShaderPropertyType.Color)
						{
							Color c = _quadMat.GetColor(pn);
							val = string.Format(CultureInfo.InvariantCulture, "({0:0.###}, {1:0.###}, {2:0.###}, {3:0.###})", c.r, c.g, c.b, c.a);
						}
						else if (t == ShaderPropertyType.Vector)
						{
							Vector4 v = _quadMat.GetVector(pn);
							val = string.Format(CultureInfo.InvariantCulture, "({0:0.###}, {1:0.###}, {2:0.###}, {3:0.###})", v.x, v.y, v.z, v.w);
						}
						else if (t == ShaderPropertyType.Texture)
						{
							Texture tx = _quadMat.GetTexture(pn);
							val = tx == null ? "null" : $"'{tx.name}' {tx.width}x{tx.height}";
						}
					}
				}
				catch (Exception e)
				{
					val = "!" + e.GetType().Name;
				}

				sb.Append("  ").Append(pn).Append(" [").Append(t).Append("] = ").Append(val).Append('\n');
			}

			return sb.ToString();
		}

		public bool SetQuadFloat(string prop, float v)
		{
			if (_quadMat == null || !_quadMat.HasProperty(prop)) return false;
			_quadMat.SetFloat(prop, v);
			return true;
		}

		public bool SetQuadColor(string prop, Color c)
		{
			if (_quadMat == null || !_quadMat.HasProperty(prop)) return false;
			_quadMat.SetColor(prop, c);
			return true;
		}

		/// <summary>Replace the quad material with a fresh one built from the named shader (dev experiments).</summary>
		public bool SetQuadShader(string name)
		{
			Shader sh = Shader.Find(name);
			if (sh == null) return false;
			var m = new Material(sh) { name = "LethalCraftScreenMaterial" };
			AdoptMaterial(m, "shader:" + name, true);
			if (_quadRenderer != null) _quadRenderer.sharedMaterial = _quadMat;
			return true;
		}

		private void OnDestroy()
		{
			if (_texture != null) Destroy(_texture);
			if (_quadMat != null) Destroy(_quadMat);
			if (_quadRenderer != null) Destroy(_quadRenderer.gameObject);
			_quadRenderer = null;
			_quadMat = null;
			_texture = null;
			try { Reader?.Dispose(); } catch { }
			Reader = null;
		}
	}
}
