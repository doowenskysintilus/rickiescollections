"use client";

import { useEffect, useRef, useState } from "react";

import { useT } from "#i18n";
import { CameraIcon, CloseIcon, ScanIcon } from "@/components/ui/icons";
import type { Translate } from "@/lib/i18n/core";
import { shrink } from "@/lib/picture";

function cameraProblem(error: unknown, t: Translate): string {
  const name = error instanceof Error ? error.name : "";
  if (name === "NotAllowedError" || name === "SecurityError")
    return t("L’accès à la caméra est refusé. Autorisez la caméra pour ce site dans les réglages du navigateur, ou choisissez une image.");
  if (name === "NotFoundError" || name === "OverconstrainedError")
    return t("Aucune caméra n’a été trouvée sur cet appareil. Choisissez plutôt une image.");
  if (name === "Insecure")
    return t("La caméra demande une connexion sécurisée (https). Choisissez plutôt une image.");
  return t("La caméra n’a pas pu démarrer. Fermez les applications qui l’utilisent, puis réessayez.");
}

/** A viewfinder: nothing is taken or analysed until the shopper presses Capturer. */
export function CameraScanner({
  onCapture,
  disabled,
}: {
  onCapture: (photo: Blob) => void;
  disabled?: boolean;
}) {
  const t = useT();
  const dialog = useRef<HTMLDialogElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const [open, setOpen] = useState(false);
  const [problem, setProblem] = useState("");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!open) return;
    dialog.current?.showModal();
    let stopped = false;
    let stream: MediaStream | null = null;
    (async () => {
      try {
        if (!navigator.mediaDevices?.getUserMedia)
          throw Object.assign(new Error(), { name: "Insecure" });
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: "environment" },
            width: { ideal: 1920 },
            height: { ideal: 1080 },
          },
          audio: false,
        });
        const view = video.current;
        if (stopped || !view) return;
        view.srcObject = stream;
        await view.play();
        setReady(true);
      } catch (error) {
        if (!stopped) setProblem(cameraProblem(error, t));
      }
    })();
    return () => {
      stopped = true;
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, [open]);

  async function capture() {
    const view = video.current;
    if (!view) return;
    try {
      const photo = await shrink(view);
      dialog.current?.close();
      onCapture(photo);
    } catch {
      setProblem(t("L’image n’a pas pu être capturée. Réessayez."));
    }
  }

  return (
    <>
      <button
        type="button"
        className="btn btn-ghost size-11 !p-0"
        aria-label={t("Scanner un article ou un code-barres avec la caméra")}
        title={t("Scanner avec la caméra")}
        disabled={disabled}
        onClick={() => {
          setProblem("");
          setReady(false);
          setOpen(true);
        }}
      >
        <ScanIcon />
      </button>
      {open && (
        <dialog
          ref={dialog}
          aria-labelledby="scan-title"
          className="modale !w-[min(34rem,calc(100vw-1.5rem))] overflow-y-auto p-0"
          onClose={() => setOpen(false)}
        >
          <div className="flex items-center justify-between gap-3 px-5 py-4">
            <h2 id="scan-title" className="font-display text-lg font-semibold">
              {t("Scanner un article ou un code-barres")}
            </h2>
            <button
              type="button"
              className="btn btn-ghost -mr-2 size-11 shrink-0 p-0"
              aria-label={t("Fermer le scanner")}
              onClick={() => dialog.current?.close()}
            >
              <CloseIcon />
            </button>
          </div>
          {/* Never so tall that Capturer leaves the screen. */}
          <div className="relative aspect-[4/3] max-h-[calc(100dvh-17rem)] w-full overflow-hidden bg-ink">
            <video ref={video} muted playsInline className="size-full object-cover" />
            {!problem && (
              <div
                aria-hidden="true"
                className="absolute inset-[9%] rounded-card border-2 border-white/85 shadow-[0_0_0_100vmax_rgb(0_0_0/0.3)]"
              />
            )}
          </div>
          <div className="flex flex-col gap-4 px-5 py-4">
            {problem ? (
              <p role="alert" className="rounded-control bg-danger-pale px-4 py-3 text-danger">
                {problem}
              </p>
            ) : (
              <p aria-live="polite" className="text-sm text-muted">
                {ready
                  ? t("Cadrez l’article entier ou son code-barres, de près et bien éclairé, puis capturez.")
                  : t("Ouverture de la caméra…")}
              </p>
            )}
            <button
              type="button"
              className="btn btn-primary w-full"
              disabled={!ready || Boolean(problem)}
              onClick={capture}
            >
              <CameraIcon />
              {t("Capturer")}
            </button>
          </div>
        </dialog>
      )}
    </>
  );
}
