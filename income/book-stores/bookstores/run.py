"""The build: Lulu files, home-print editions, sampler, store pages and pictures,
prices, the edition table and the owner's Hebrew handover."""
import datetime
import json
import os
import platform
import re
import shutil

import pypdf
import reportlab
from pypdf import PdfReader, PdfWriter, Transformation

from . import config, docs, images, impose, lulu, money, pages, pkg, texts

HERE = pkg.HERE


def say(text):
    print(text, flush=True)


def write_json(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=1, ensure_ascii=False)
        handle.write("\n")


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text if text.endswith("\n") else text + "\n")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def file_entry(path, base):
    entry = {"path": os.path.relpath(path, base), "bytes": os.path.getsize(path),
             "sha256": pkg.sha256(path)}
    if path.endswith(".pdf"):
        reader = PdfReader(path)
        box = reader.pages[0].mediabox
        entry.update(pages=len(reader.pages), page_size_pt=[round(float(box.width), 3),
                                                             round(float(box.height), 3)])
    return entry


def repository_root(folder):
    while True:
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def inside(path, folder):
    path, folder = os.path.abspath(path), os.path.abspath(folder)
    return os.path.commonpath([path, folder]) == folder


def check_out_dir(out):
    root = repository_root(HERE) or HERE
    if inside(out, root) or inside(out, HERE):
        raise SystemExit("--out must be outside the repository: finished products are not source")


def read_owner_notes(path):
    """The owner's own notes for gate 0 of the handover: one note per non-empty line of
    `path`, a file outside the repository (the notes are about him, and this folder is
    public). None when no file is given."""
    if not path:
        return None
    path = os.path.abspath(path)
    if inside(path, repository_root(HERE) or HERE) or inside(path, HERE):
        raise SystemExit("--owner-notes must be outside the repository: the notes are private")
    with open(path, encoding="utf-8") as handle:
        notes = [line.strip() for line in handle if line.strip()]
    if not notes:
        raise SystemExit("--owner-notes %s holds no note" % path)
    return notes


def wanted_books(wave, garden_named):
    slugs = [s for s, b in config.BOOKS.items() if b["wave"] <= wave]
    if not garden_named:
        slugs = [s for s in slugs if not config.BOOKS[s].get("needs_naming_check")]
    return slugs


def wanted_products(wave, slugs):
    keys = []
    for key, product in config.PRODUCTS.items():
        if product["wave"] > wave:
            continue
        if product["book"] and product["book"] not in slugs:
            continue
        if key == "library-bundle" and not all(s in slugs for s in config.BOOKS):
            continue
        keys.append(key)
    return keys


# ------------------------------------------------------------------ previews


def preview(pdf, page, out, width=900):
    im = images.render(pdf, page, width=width)
    im.save(out, "PNG", optimize=True)
    return out


# ------------------------------------------------------------------ Lulu


def build_lulu(mods, pb, out, font_dir):
    slug_ = pb["slug"]
    spec = config.BOOKS[slug_]
    folder = os.path.join(out, "lulu", slug_)
    os.makedirs(folder, exist_ok=True)
    interior_path, summary, tried = lulu.build_interior(mods, pb, folder, spec["lulu_gutters"],
                                                        font_dir=font_dir)
    pages_ = summary["pages"]
    if pages_ != pb["info"]["interior"]["pages"]:
        raise SystemExit("%s: Lulu interior has %d pages, the paperback %d" % (
            slug_, pages_, pb["info"]["interior"]["pages"]))
    cover_path = os.path.join(folder, "cover.pdf")
    cover = lulu.build_cover(mods, pb, pages_, cover_path, font_dir=font_dir)
    row = money.lulu_row(pb["meta"]["title"], tuple(pb["book"]["trim_in"]), pages_,
                         spec["lulu_list_usd"])
    w_in, h_in = money.lulu_cover_in(pb["book"]["trim_in"][0], pb["book"]["trim_in"][1], pages_)
    if abs(cover["width_in"] - float(w_in)) > 0.001 or abs(cover["height_in"] - float(h_in)) > 0.001:
        raise SystemExit("%s: cover size does not follow Lulu's formula" % slug_)
    listing = texts.lulu_listing(pb, row, pb["info"]["author"])
    for _, value in listing["paste"]:
        faults = texts.rule_problems(value, "lulu")
        if faults:
            raise SystemExit("%s Lulu listing: %s" % (slug_, "; ".join(faults)))
    write_json(os.path.join(folder, "listing.json"), listing)
    write_text(os.path.join(folder, "listing.md"), texts.page_markdown(listing))
    prev = os.path.join(folder, "previews")
    os.makedirs(prev, exist_ok=True)
    puzzle_page = summary.get("first_puzzle_page", 7)
    shots = [preview(cover_path, 1, os.path.join(prev, "cover.png"), width=1400),
             preview(interior_path, 1, os.path.join(prev, "page-001.png")),
             preview(interior_path, puzzle_page, os.path.join(prev, "page-%03d.png" % puzzle_page))]
    if summary.get("first_lesson_page"):
        n = summary["first_lesson_page"]
        shots.append(preview(interior_path, n, os.path.join(prev, "page-%03d.png" % n)))
    info = {
        "book": slug_, "store": "Lulu Bookstore", "author": pb["info"]["author"],
        "from_paperback": pb["proof"],
        "interior": {"pages": pages_, "gutter_in": summary["gutter_in"],
                     "copied_from_kdp": summary.get("copied_from_kdp", False),
                     "min_reader_text_pt": summary.get("min_reader_text_pt", 16),
                     "first_puzzle_page": puzzle_page, "tried": tried,
                     "top_in": lulu.TOP_IN if not summary.get("copied_from_kdp") else 0.5,
                     "outside_bottom_in": 0.5},
        "cover": cover, "price": row,
        "files": {name: file_entry(os.path.join(folder, name), out)
                  for name in ("interior.pdf", "cover.pdf", "listing.json", "listing.md")},
        "previews": [os.path.relpath(p, out) for p in shots],
    }
    write_json(os.path.join(folder, "build-info.json"), info)
    say("lulu %s: %d pages, inside margin %.2f in, cover %.4f x %.4f in, %s USD, revenue %.2f" % (
        slug_, pages_, summary["gutter_in"], cover["width_in"], cover["height_in"],
        spec["lulu_list_usd"], row["revenue_usd"]))
    return info, listing


# ------------------------------------------------------------------ home print


def build_printable(mods, pb, out, inputs_dir, font_dir):
    slug_ = pb["slug"]
    spec = config.BOOKS[slug_]
    folder = os.path.join(out, "printables", slug_)
    os.makedirs(folder, exist_ok=True)
    files, editions = {}, {}
    if spec["printable"] == "copy":
        source = os.path.join(inputs_dir, spec["printable_dir"])
        src_info = pkg.read_json(os.path.join(source, "build-info.json"))
        if src_info.get("puzzles_from") != slug_:
            raise SystemExit("%s: the printable edition is not made from this book" % slug_)
        for sheet, name in spec["printable_files"].items():
            src = os.path.join(source, name)
            if pkg.sha256(src) != src_info["files"][name]["sha256"]:
                raise SystemExit("%s differs from its build-info.json" % src)
            dst = os.path.join(folder, "%s-%s.pdf" % (slug_, sheet))
            shutil.copyfile(src, dst)
            ed = src_info["editions"][sheet]
            reader = PdfReader(dst)
            howto = next(i + 1 for i in range(len(reader.pages))
                         if page_text(reader, i).lstrip().startswith("How to play"))
            editions[sheet] = {"pages": ed["pages"], "copied_from": "the generator's printable edition",
                               "source_sha256": src_info["files"][name]["sha256"], "scale": None,
                               "solutions_page": ed["solutions_page"],
                               "first_puzzle_page": ed["first_puzzle_page"],
                               "first_lesson_page": ed["first_lesson_page"],
                               "howto_page": howto,
                               "lesson_pages": ed.get("lesson_page_numbers", [])}
            files[os.path.basename(dst)] = file_entry(dst, out)
    else:
        interior = pb["info"]["interior"]
        title, author = pb["meta"]["title"], pb["info"]["author"]
        for sheet, size in impose.SHEETS.items():
            cover = os.path.join(folder, ".cover-%s.pdf" % sheet)
            drawn = pages.printable_cover(mods, pb["book"], pb["data"], size, cover, author,
                                          spec.get("printable_subtitle_cut"), font_dir=font_dir)
            readme = os.path.join(folder, ".readme-%s.pdf" % sheet)
            paper = "US Letter" if sheet == "letter" else "A4"
            pages.readme_page(mods, readme, size, paper, title, author,
                              pb["info"]["year"], interior["solutions_page"], 2, font_dir=font_dir,
                              title_page_names_size=spec.get("printable_title_page_names_size", False))
            dst = os.path.join(folder, "%s-%s.pdf" % (slug_, sheet))
            summary = impose.impose_book(pb["interior"], tuple(pb["book"]["trim_in"]),
                                         interior["gutter_in"], size, dst, front_pdfs=(cover, readme),
                                         title=title, author=author)
            os.remove(cover)
            os.remove(readme)
            if summary["pages_before_book"] != 2:
                raise SystemExit("unexpected front matter in %s" % dst)
            editions[sheet] = dict(summary, source_sha256=pb["proof"]["kdp_interior_sha256"],
                                   cover=drawn,
                                   solutions_page=interior["solutions_page"] + 2,
                                   first_puzzle_page=interior["first_puzzle_page"] + 2,
                                   howto_page=4 + 2,
                                   lesson_pages=[n + 2 for n in interior.get("lesson_page_numbers", [])])
            files[os.path.basename(dst)] = file_entry(dst, out)
    counts = [e["pages"] for e in editions.values()]
    if len(set(counts)) != 1:
        raise SystemExit("%s: the two paper sizes have different page counts" % slug_)
    prev = os.path.join(folder, "previews")
    os.makedirs(prev, exist_ok=True)
    letter = os.path.join(folder, "%s-letter.pdf" % slug_)
    ed = editions["letter"]
    shown = [1, 2, ed["first_puzzle_page"], ed["solutions_page"]]
    shots = [preview(letter, n, os.path.join(prev, "letter-page-%03d.png" % n)) for n in shown]
    shots.append(preview(os.path.join(folder, "%s-a4.pdf" % slug_), ed["first_puzzle_page"],
                         os.path.join(prev, "a4-page-%03d.png" % ed["first_puzzle_page"])))
    info = {"book": slug_, "edition": "home print, US Letter and A4", "author": pb["info"]["author"],
            "method": spec["printable"], "from_paperback": pb["proof"],
            "kdp_trim_in": pb["book"]["trim_in"], "kdp_gutter_in": pb["info"]["interior"]["gutter_in"],
            "editions": editions, "files": files,
            "previews": [os.path.relpath(p, out) for p in shots]}
    write_json(os.path.join(folder, "build-info.json"), info)
    say("printable %s: %d pages per file (%s)" % (slug_, counts[0], spec["printable"]))
    return info


def page_text(reader, index):
    return reader.pages[index].extract_text() or ""


def merge_covers(page_pdf, rects, cover_pdfs):
    """Draw page 1 of each of `cover_pdfs` into the first page of `page_pdf`, scaled to
    its rectangle (x, y, width, height); vector, clipped to the cover's own page."""
    reader = PdfReader(page_pdf)
    writer = PdfWriter(clone_from=reader)
    page = writer.pages[0]
    for (x, y, width, _), cover_pdf in zip(rects, cover_pdfs):
        cover = PdfReader(cover_pdf).pages[0]
        k = width / float(cover.mediabox.width)
        page.merge_transformed_page(cover, Transformation().scale(k, k).translate(x, y))
    page.compress_content_streams()
    with open(page_pdf, "wb") as handle:
        writer.write(handle)


def build_sampler(mods, out, author, printables, metas, font_dir):
    folder = os.path.join(out, "printables", "sampler")
    os.makedirs(folder, exist_ok=True)
    base = slug(author) + "-sampler"
    sud, bird = printables["sudoku-ladder"], printables["birdwatcher"]
    files, editions = {}, {}
    contents = ["How to play sudoku, the first lesson of The Sudoku Ladder, its puzzles 1 to 3 "
                "and their solutions",
                "How to play, puzzles 1 to 3 and their solutions from Birdwatcher’s Word Search"]
    printable_titles = [texts.fill(config.PRODUCTS[k]["name"], {"author": author})
                        for k in ("sudoku-ladder-printable", "birdwatcher-printable")]
    paperback_titles = ["%s (paperback)" % metas[s]["title"] for s in ("sudoku-ladder", "birdwatcher")]
    for sheet, size in impose.SHEETS.items():
        paper = "US Letter" if sheet == "letter" else "A4"
        front = os.path.join(folder, ".front-%s.pdf" % sheet)
        back = os.path.join(folder, ".back-%s.pdf" % sheet)
        sud_pdf = os.path.join(out, sud["files"]["sudoku-ladder-%s.pdf" % sheet]["path"])
        bird_pdf = os.path.join(out, bird["files"]["birdwatcher-%s.pdf" % sheet]["path"])
        sr, br = PdfReader(sud_pdf), PdfReader(bird_pdf)
        ratios = [float(r.pages[0].mediabox.width) / float(r.pages[0].mediabox.height) for r in (sr, br)]
        w = pages.Writer(mods, front, size, "%s Sampler" % author, author, font_dir)
        rects = pages.sampler_title_page(w, author, paper, contents, ratios)
        w.save()
        merge_covers(front, rects, (sud_pdf, bird_pdf))
        w = pages.Writer(mods, back, size, "%s Sampler" % author, author, font_dir)
        pages.sampler_closing_page(w, printable_titles, paperback_titles, author)
        w.save()
        se, be = sud["editions"][sheet], bird["editions"][sheet]
        picks = []
        picks += [("sudoku", sr, se["howto_page"] - 1), ("sudoku", sr, se["first_lesson_page"] - 1)]
        picks += [("sudoku", sr, se["first_puzzle_page"] - 1 + k) for k in range(3)]
        picks += [("sudoku", sr, se["solutions_page"] - 1)]
        picks += [("birds", br, be["howto_page"] - 1)]
        picks += [("birds", br, be["first_puzzle_page"] - 1 + k) for k in range(3)]
        picks += [("birds", br, be["solutions_page"] - 1)]
        writer = PdfWriter()
        writer.append(front)
        used = []
        for book, reader, index in picks:
            text = page_text(reader, index)
            writer.add_page(reader.pages[index])
            used.append({"book": book, "source_page": index + 1, "first_line": text.strip().split("\n")[0][:60]})
        writer.append(back)
        writer.add_metadata({"/Title": "%s Sampler" % author, "/Author": author})
        dst = os.path.join(folder, "%s-%s.pdf" % (base, sheet))
        with open(dst, "wb") as handle:
            writer.write(handle)
        os.remove(front)
        os.remove(back)
        editions[sheet] = {"pages": len(picks) + 2, "pages_used": used,
                           "covers_on_page_1": [{"from": os.path.relpath(p, out), "page": 1,
                                                 "rect_pt": [round(v, 1) for v in r]}
                                                for p, r in zip((sud_pdf, bird_pdf), rects)]}
        files[os.path.basename(dst)] = file_entry(dst, out)
    prev = os.path.join(folder, "previews")
    os.makedirs(prev, exist_ok=True)
    letter = os.path.join(folder, "%s-letter.pdf" % base)
    n = editions["letter"]["pages"]
    shots = [preview(letter, k, os.path.join(prev, "letter-page-%03d.png" % k)) for k in (1, 3, 8, n)]
    info = {"edition": "free sampler", "author": author, "editions": editions, "files": files,
            "previews": [os.path.relpath(p, out) for p in shots]}
    write_json(os.path.join(folder, "build-info.json"), info)
    say("sampler: %d pages per file" % n)
    return info


# ------------------------------------------------------------------ store pages and pictures


def product_values(key, out, printables, sampler, pbs):
    product = config.PRODUCTS[key]
    if key == "sampler":
        pdf_info = sampler
        return {"pages": sampler["editions"]["letter"]["pages"]}, pdf_info
    if key == "library-bundle":
        return {"puzzles": sum(len(pbs[s]["data"]["puzzles"]) for s in config.BOOKS)}, None
    pb = pbs[product["book"]]
    pinfo = printables[product["book"]]
    values = {"puzzles": len(pb["data"]["puzzles"]), "pages": pinfo["editions"]["letter"]["pages"]}
    totals = pb["data"].get("totals", {})
    if totals:
        values.update(names="{:,}".format(totals["names_to_find"]), birds=totals["different_birds"])
        bands = {}
        for p in pb["data"]["puzzles"]:
            bands[p["band"]] = bands.get(p["band"], 0) + 1
        if len(set(bands.values())) != 1:
            raise SystemExit("the word-search bands are not equal: %s" % bands)
        values["band"] = next(iter(bands.values()))
    return values, pinfo


def product_files(key, printables, sampler):
    if key == "sampler":
        return [f["path"] for f in sampler["files"].values()]
    if key == "library-bundle":
        return [f["path"] for s in config.BOOKS for f in printables[s]["files"].values()]
    return [f["path"] for f in printables[config.PRODUCTS[key]["book"]]["files"].values()]


def store_pictures(key, out, folder_by_store, printables, sampler, fonts, texts_):
    """Pictures for every store, from renders of the product's own PDF (letter size)."""
    if key == "library-bundle":
        return bundle_pictures(out, folder_by_store, printables, fonts, texts_)
    made = {}
    if key == "sampler":
        letter = os.path.join(out, [f["path"] for f in sampler["files"].values()
                                    if f["path"].endswith("-letter.pdf")][0])
        n = sampler["editions"]["letter"]["pages"]
        covers = [os.path.join(out, printables[b]["files"]["%s-letter.pdf" % b]["path"])
                  for b in ("sudoku-ladder", "birdwatcher")]
        cover_src = [(os.path.relpath(c, out), 1) for c in covers]
        front = images.pair(*[images.trim_white(images.render(c, 1, width=1000)) for c in covers])
        page_srcs = [(letter, 5), (letter, 10)]
        shot_srcs = [(letter, 1), (letter, 3), (letter, 5), (letter, 10)]
        ground = images.ground_colour(images.trim_white(images.render(covers[0], 1, width=400)))
        caption = "Free sampler, %d pages: puzzles from two books, with their solutions" % n
    else:
        book = config.PRODUCTS[key]["book"]
        pinfo = printables[book]
        letter = os.path.join(out, pinfo["files"]["%s-letter.pdf" % book]["path"])
        ed = pinfo["editions"]["letter"]
        front = images.trim_white(images.render(letter, 1, width=1400))
        cover_src = [(os.path.relpath(letter, out), 1)]
        lesson = ed.get("first_lesson_page") or ed.get("howto_page")
        page_srcs = [(letter, lesson), (letter, ed["first_puzzle_page"])]
        shot_srcs = [(letter, 1), (letter, lesson), (letter, ed["first_puzzle_page"]),
                     (letter, ed["solutions_page"])]
        ground = images.ground_colour(front)
        caption = "Printable edition: US Letter and A4 PDFs, %d pages each" % ed["pages"]
    page_ims = [images.render(pdf, n, width=900) for pdf, n in page_srcs]
    sources = [{"pdf": p, "page": n} for p, n in cover_src] + [
        {"pdf": os.path.relpath(pdf, out), "page": n} for pdf, n in page_srcs]
    for store, folder in folder_by_store.items():
        entries = {}
        if store == "itch":
            path = os.path.join(folder, "cover-630x500.png")
            images.save_png(images.compose((630, 500), ground, front, page_ims[1:], None, fonts),
                            path, (630, 500))
            entries["cover-630x500.png"] = sources
            for index, (pdf, n) in enumerate(shot_srcs, start=1):
                shot = images.render(pdf, n, width=1200)
                name = "shot-%d.png" % index
                shot.save(os.path.join(folder, name), "PNG", optimize=True)
                entries[name] = [{"pdf": os.path.relpath(pdf, out), "page": n}]
        elif store == "gumroad":
            path = os.path.join(folder, "cover-1280x720.png")
            images.save_png(images.compose((1280, 720), ground, front, page_ims, caption, fonts),
                            path, (1280, 720))
            entries["cover-1280x720.png"] = sources
            path = os.path.join(folder, "thumb-600x600.png")
            images.save_png(images.compose_square_cover((600, 600), ground, front), path, (600, 600))
            entries["thumb-600x600.png"] = sources[:1]
        elif store == "payhip":
            path = os.path.join(folder, "image-1200x1200.png")
            images.save_png(images.compose((1200, 1200), ground, front, page_ims[1:], caption, fonts),
                            path, (1200, 1200))
            entries["image-1200x1200.png"] = sources
        made[store] = entries
    return made


def bundle_pictures(out, folder_by_store, printables, fonts, texts_):
    """The bundle's pictures, made from page 1 (the cover) of each book's printable
    edition: the covers side by side or 2 x 2, and one screenshot per cover on itch.io."""
    books = list(config.BOOKS)
    letters = [os.path.join(out, printables[b]["files"]["%s-letter.pdf" % b]["path"]) for b in books]
    covers = [images.trim_white(images.render(p, 1, width=1000)) for p in letters]
    sources = [{"pdf": os.path.relpath(p, out), "page": 1} for p in letters]
    caption = "Four printable puzzle books: US Letter and A4 PDFs, %s puzzles" % texts_["values"]["puzzles"]
    made = {}
    for store, folder in folder_by_store.items():
        entries = {}
        if store == "itch":
            path = os.path.join(folder, "cover-630x500.png")
            images.save_png(images.covers_grid((630, 500), covers, None, fonts), path, (630, 500))
            entries["cover-630x500.png"] = sources
            for index, (pdf, src) in enumerate(zip(letters, sources), start=1):
                name = "shot-%d.png" % index
                images.render(pdf, 1, width=1200).save(os.path.join(folder, name), "PNG", optimize=True)
                entries[name] = [src]
        elif store == "gumroad":
            path = os.path.join(folder, "cover-1280x720.png")
            images.save_png(images.covers_grid((1280, 720), covers, caption, fonts), path, (1280, 720))
            entries["cover-1280x720.png"] = sources
            path = os.path.join(folder, "thumb-600x600.png")
            images.save_png(images.covers_grid((600, 600), covers, None, fonts), path, (600, 600))
            entries["thumb-600x600.png"] = sources
        elif store == "payhip":
            path = os.path.join(folder, "image-1200x1200.png")
            images.save_png(images.covers_grid((1200, 1200), covers, caption, fonts), path, (1200, 1200))
            entries["image-1200x1200.png"] = sources
        made[store] = entries
    return made


def build_stores(mods, out, author, keys, printables, sampler, pbs, font_dir):
    fonts = mods["layout"].find_fonts(font_dir)
    all_pages = []
    info = {}
    for key in keys:
        values, _ = product_values(key, out, printables, sampler, pbs)
        texts_ = texts.product_texts(key, values, author)
        files = product_files(key, printables, sampler)
        folders = {}
        for store in config.STORE_ORDER:
            folders[store] = os.path.join(out, "stores", store, key)
            os.makedirs(folders[store], exist_ok=True)
        pictures = store_pictures(key, out, folders, printables, sampler, fonts,
                                  dict(texts_, values=values))
        for store in config.STORE_ORDER:
            pics = sorted(pictures.get(store, {}))
            page = texts.store_page(store, key, texts_, files, pics)
            for field, value in page["paste"]:
                faults = texts.rule_problems(value, store)
                if faults:
                    raise SystemExit("%s on %s, %s: %s" % (key, store, field, "; ".join(faults)))
            page["values"] = values
            page["picture_sources"] = pictures.get(store, {})
            write_json(os.path.join(folders[store], "page.json"), page)
            write_text(os.path.join(folders[store], "page.md"), texts.page_markdown(page))
            all_pages.append(page)
        info[key] = {"values": values, "price_usd": texts_["price_usd"], "name": texts_["name"],
                     "files": files}
        say("store pages %s: %s" % (key, ", ".join(config.STORE_ORDER)))
    return all_pages, info


# ------------------------------------------------------------------ the whole build


def build(args):
    out = os.path.abspath(args.out)
    check_out_dir(out)
    owner_notes = read_owner_notes(getattr(args, "owner_notes", None))
    os.makedirs(out, exist_ok=True)
    mods = pkg.load(args.pkg)
    slugs = wanted_books(args.wave, args.garden_named)
    dirs = {"pb": args.pb, "pb2": args.pb2}
    pbs = {}
    for s in slugs:
        folder = dirs[config.BOOKS[s]["input"]]
        if not folder:
            raise SystemExit("%s needs --%s" % (s, config.BOOKS[s]["input"]))
        folder = os.path.abspath(folder)
        if inside(out, folder) or inside(folder, out):
            raise SystemExit("--out and the paperback folders must not hold each other")
        pbs[s] = pkg.load_paperback(mods, s, folder)
        if args.author != pbs[s]["info"]["author"]:
            raise SystemExit("--author must equal the paperback's author exactly (KDP author field)")
        say("%s: %d puzzles re-proved, fingerprints equal the paperback's registry" % (
            s, pbs[s]["proof"]["puzzles_reproved"]))
    # the generator must still lay out each KDP interior byte for byte: then a Lulu
    # interior differs from the paperback only by the margin we asked for
    reproduced = {}
    for s, pb in pbs.items():
        scratch = os.path.join(out, ".repro-%s.pdf" % s)
        pkg.render_interior(mods, pb, scratch, font_dir=args.font_dir)
        reproduced[s] = pkg.sha256(scratch) == pb["proof"]["kdp_interior_sha256"]
        os.remove(scratch)
        if not reproduced[s]:
            raise SystemExit("%s: the generator no longer reproduces the KDP interior; stop" % s)
    # every text that sells a book says what its paperback tells KDP about AI-made images
    unsaid = texts.ai_images_unsaid({s: texts.images_said(pbs[s]["meta"]) for s in slugs},
                                    wanted_products(args.wave, slugs))
    if unsaid:
        raise SystemExit("the paperback declares AI-made images on KDP, but the AI line of %s does "
                         "not (config.AI_IMAGES)" % ", ".join(unsaid))
    lulu_info, listings = {}, []
    for s in slugs:
        lulu_info[s], listing = build_lulu(mods, pbs[s], out, args.font_dir)
        listings.append(listing)
    printables = {}
    for s in slugs:
        printables[s] = build_printable(mods, pbs[s], out, os.path.abspath(dirs["pb"]), args.font_dir)
    sampler = build_sampler(mods, out, args.author, printables,
                            {s: pbs[s]["meta"] for s in slugs}, args.font_dir)
    keys = wanted_products(args.wave, slugs)
    store_pages, products = build_stores(mods, out, args.author, keys, printables, sampler, pbs,
                                         args.font_dir)
    lulu_rows = [lulu_info[s]["price"] for s in slugs]
    digital_rows = [money.digital_row(products[k]["name"], products[k]["price_usd"]) for k in keys]
    write_json(os.path.join(out, "prices.json"), {"lulu": lulu_rows, "digital": digital_rows})
    write_text(os.path.join(out, "prices.md"), docs.prices_md(lulu_rows, digital_rows))
    country = args.seller_country
    write_text(os.path.join(out, "where.md"), docs.where_md(country))
    handover = docs.handover_he(store_pages, listings, products, lulu_info, sampler, args.author,
                                printables=printables, country=country, owner_notes=owner_notes)
    write_text(os.path.join(out, "handover-he.md"), handover)
    missing = [v for v in texts.paste_values(store_pages + listings) if v not in handover]
    if missing:
        raise SystemExit("the handover misses %d paste values" % len(missing))
    code = pkg.code_files(mods)
    info = {
        "built": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "python": platform.python_version(), "reportlab": reportlab.Version,
        "pypdf": pypdf.__version__, "pillow": images.Image.__version__,
        "author": args.author, "seller_country": country,
        "owner_notes": ({"path": os.path.abspath(args.owner_notes), "lines": len(owner_notes),
                         "sha256": pkg.sha256(args.owner_notes)} if owner_notes else None),
        "wave": args.wave, "books": slugs,
        "products": keys,
        "inputs": {s: {"folder": os.path.dirname(pbs[s]["folder"]), **pbs[s]["proof"]} for s in slugs},
        "generator_reproduces_kdp_interiors": reproduced,
        # which generator made this folder: the verify step fails unless it is the
        # repository's own and its code is unchanged, so a copy's build is a dry run only
        "generator": {"path": mods["dir"], "repository": pkg.is_repository(mods["dir"]),
                      "code_files": code, "sources_sha256": pkg.fingerprint(mods["dir"], code)},
        "lulu": {s: {"gutter_in": lulu_info[s]["interior"]["gutter_in"],
                     "pages": lulu_info[s]["interior"]["pages"]} for s in slugs},
    }
    write_json(os.path.join(out, "build-info.json"), info)
    say("built into %s" % out)
    return info
