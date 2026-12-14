"""Z-Image-Turbo text-to-image backend (mflux on Apple Silicon; Diffusers CUDA/MPS)."""

from __future__ import annotations

from pathlib import Path

HF_REPO = "Tongyi-MAI/Z-Image-Turbo"


def mflux_z_image_available() -> bool:
    try:
        from mflux.models.common.config import ModelConfig  # noqa: F401
        from mflux.models.z_image import ZImage  # noqa: F401

        return True
    except Exception:
        return False


def diffusers_z_image_available() -> bool:
    try:
        import torch  # noqa: F401
        from diffusers import ZImagePipeline  # noqa: F401

        return True
    except Exception:
        return False


def z_image_available() -> bool:
    return mflux_z_image_available() or diffusers_z_image_available()


def _save_result(result: object, dest: Path) -> None:
    if hasattr(result, "save"):
        try:
            result.save(dest, overwrite=True)  # type: ignore[misc]
        except TypeError:
            result.save(dest)  # type: ignore[misc]
        return
    image = getattr(result, "image", result)
    if hasattr(image, "save"):
        image.save(dest)
        return
    if isinstance(image, (str, Path)):
        Path(image).replace(dest)
        return
    raise RuntimeError(f"Unexpected Z-Image result type: {type(result)!r}")


def _generate_mflux(
    prompt: str,
    *,
    dest: Path,
    width: int,
    height: int,
    num_steps: int,
    seed: int,
) -> Path:
    from mflux.models.common.config import ModelConfig
    from mflux.models.z_image import ZImage

    try:
        model = ZImage(quantize=8, model_config=ModelConfig.z_image_turbo())
    except Exception as exc:
        raise RuntimeError(
            "Failed to load Z-Image-Turbo via mflux. "
            "Check HF cache / disk space (~33 GB), or use flux-image path-demo."
        ) from exc

    try:
        result = model.generate_image(
            seed=int(seed),
            prompt=str(prompt or "a calm still life"),
            num_inference_steps=max(1, int(num_steps)),
            width=int(width),
            height=int(height),
            guidance=0.0,
        )
    except Exception as exc:
        raise RuntimeError(
            f"mflux Z-Image-Turbo generate_image failed: {exc}. "
            "Ensure Real inference mode and that weights finished downloading."
        ) from exc

    _save_result(result, dest)
    if not dest.is_file():
        raise RuntimeError(f"mflux Z-Image-Turbo did not write image to {dest}")
    return dest


def _generate_diffusers(
    prompt: str,
    *,
    dest: Path,
    width: int,
    height: int,
    num_steps: int,
    seed: int,
) -> Path:
    import torch
    from diffusers import ZImagePipeline

    if torch.cuda.is_available():
        device = "cuda"
        dtype = torch.bfloat16
    elif getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        device = "mps"
        dtype = torch.bfloat16
    else:
        device = "cpu"
        dtype = torch.float32

    try:
        pipe = ZImagePipeline.from_pretrained(
            HF_REPO,
            torch_dtype=dtype,
            low_cpu_mem_usage=False,
        )
        pipe.to(device)
        if device != "cuda":
            pipe.enable_attention_slicing()
        generator = torch.Generator(device if device != "mps" else "cpu").manual_seed(int(seed))
        image = pipe(
            prompt=str(prompt or "a calm still life"),
            height=int(height),
            width=int(width),
            num_inference_steps=max(1, int(num_steps)),
            guidance_scale=0.0,
            generator=generator,
        ).images[0]
    except Exception as exc:
        raise RuntimeError(
            f"Diffusers Z-Image-Turbo failed on {device}: {exc}. "
            "Install z-image-turbo from Model Browser, or use flux-image path-demo."
        ) from exc

    image.save(dest)
    if not dest.is_file():
        raise RuntimeError(f"Diffusers Z-Image-Turbo did not write image to {dest}")
    return dest


def generate_png(
    prompt: str,
    *,
    dest: Path,
    width: int = 512,
    height: int = 512,
    num_steps: int = 9,
    seed: int = 42,
) -> Path:
    """Generate a still with Z-Image-Turbo and write ``dest`` (PNG).

    Apple Silicon prefers mflux (MLX, 8-bit). NVIDIA uses Diffusers bf16.
    Turbo CFG is pinned at 0. First Real render may download ~33 GB.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    try:
        import torch

        cuda = bool(torch.cuda.is_available())
    except Exception:
        cuda = False

    errors: list[str] = []
    if not cuda and mflux_z_image_available():
        try:
            return _generate_mflux(
                prompt,
                dest=dest,
                width=width,
                height=height,
                num_steps=num_steps,
                seed=seed,
            )
        except Exception as exc:
            errors.append(f"mflux: {exc}")

    if diffusers_z_image_available():
        try:
            return _generate_diffusers(
                prompt,
                dest=dest,
                width=width,
                height=height,
                num_steps=num_steps,
                seed=seed,
            )
        except Exception as exc:
            errors.append(f"diffusers: {exc}")

    if cuda and mflux_z_image_available():
        try:
            return _generate_mflux(
                prompt,
                dest=dest,
                width=width,
                height=height,
                num_steps=num_steps,
                seed=seed,
            )
        except Exception as exc:
            errors.append(f"mflux: {exc}")

    detail = "; ".join(errors) if errors else "mflux ZImage and Diffusers ZImagePipeline are not importable"
    raise RuntimeError(
        "Z-Image-Turbo is not ready. Install z-image-turbo from the Model Browser "
        f"(mflux on Mac, Diffusers + torch on CUDA). {detail}"
    )
