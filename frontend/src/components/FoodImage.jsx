import { useState } from "react";

export default function FoodImage({
  src,
  alt,
  className = "",
  style = {},
  onError,
}) {
  const [loaded, setLoaded] = useState(false);
  const [errored, setErrored] = useState(false);

  const validSrc = typeof src === "string" ? src.trim() : "";
  if (!validSrc || errored) {
    return null;
  }

  return (
    <div className={`food-image-container ${className}`} style={style}>
      {!loaded && <div className="food-image-skeleton" aria-hidden="true" />}
      <img
        src={validSrc}
        alt={alt}
        loading="lazy"
        onLoad={() => setLoaded(true)}
        onError={() => {
          setErrored(true);
          onError?.();
        }}
        className={`food-image-img${loaded ? " loaded" : ""}`}
      />
    </div>
  );
}
