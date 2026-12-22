import Link from "next/link";
import { GalleryVerticalEnd } from "lucide-react";

export default function BrandLink() {
  return (
    <Link className="flex items-center gap-2 font-medium" href="/">
      <span className="flex size-6 items-center justify-center rounded-md bg-primary text-primary-foreground">
        <GalleryVerticalEnd className="size-4" />
      </span>
      CTX11
    </Link>
  );
}
