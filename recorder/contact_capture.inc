// Optional post-collision snapshot of the standard AttackModule contact lists.
struct ContactRecord {
    unsigned owner, other, word20, group;
    unsigned long node;
    unsigned char slot, kind, byte32, padding;
    unsigned reserved;
};
static_assert(sizeof(ContactRecord) == 32);
struct ContactHeader {
    unsigned magic, count, flags, reserved;
    unsigned long session, begins, collisions, ends;
};
JournalFile contact_journal{"sd:/libultimate/contact-history.bin", 32L * 1024 * 1024};
bool contact_trace_enabled;
ContactRecord contact_rows[256], retained_rows[256];
void record_contact_history() {
    ContactHeader h{
        0x32484341,         0, header.flags, 0, session, header.object_begins, header.collision_passes,
        header.fighter_ends};
    unsigned retained_count = 0;
    for (unsigned i = 0; i < header.objects; ++i) {
        if (objects[i].category != 0 && objects[i].category != 1 && objects[i].category != 4)
            continue;
        auto object = current_object(objects[i].id);
        if (!object)
            continue;
        auto module = at<void*>(at<void*>(object, 0x20), 0xa0);
        if (!module || at<unsigned long>(module, 0) != image_base + 0x405b3d0)
            continue;
        int groups = at<int>(module, 0x30);
        auto table = at<char*>(module, 0x28);
        if (groups < 0 || groups > 64 || (groups && !table)) {
            h.flags |= 1u << 24;
            continue;
        }
        for (int g = 0; g < groups; ++g) {
            auto sentinel = table + 0x2d0 * g + 0x248;
            auto node = at<char*>(sentinel, 8);
            for (unsigned seen = 0; node != sentinel; node = at<char*>(node, 8), ++seen) {
                if (!node || seen >= 128 || h.count == 256) {
                    h.flags |= 1u << 25;
                    break;
                }
                contact_rows[h.count++] = {objects[i].id,
                                           at<unsigned>(node, 0x24),
                                           at<unsigned>(node, 0x20),
                                           unsigned(g),
                                           reinterpret_cast<unsigned long>(node),
                                           at<unsigned char>(node, 0x33),
                                           at<unsigned char>(node, 0x2f),
                                           at<unsigned char>(node, 0x32),
                                           0,
                                           0};
            }
            // The comparison routine separately walks the list referenced by group + 0x268.
            auto group = table + 0x2d0 * g;
            auto retained = at<char*>(group, 0x268);
            if (!retained) {
                h.flags |= 1u << 26;
                continue;
            }
            auto tag = at<unsigned char>(group, 0x2be);
            for (auto record = at<char*>(retained, 8); record != retained;
                 record = at<char*>(record, 8)) {
                if (!record || retained_count == 256) {
                    h.flags |= 1u << 26;
                    break;
                }
                unsigned meta = at<unsigned short>(record, 0x2a) | (unsigned(tag) << 16) |
                                (unsigned(at<unsigned char>(record, 0x34)) << 24);
                retained_rows[retained_count++] = {objects[i].id,
                                                   at<unsigned>(record, 0x24),
                                                   at<unsigned>(record, 0x20),
                                                   unsigned(g),
                                                   reinterpret_cast<unsigned long>(record),
                                                   at<unsigned char>(record, 0x33),
                                                   at<unsigned char>(record, 0x2f),
                                                   at<unsigned char>(record, 0x32),
                                                   at<unsigned char>(record, 0x39),
                                                   meta};
            }
        }
    }
    h.reserved = retained_count;
    const JournalPart parts[] = {{&h, sizeof(h)},
                                 {contact_rows, unsigned(h.count * sizeof(ContactRecord))},
                                 {retained_rows, unsigned(retained_count * sizeof(ContactRecord))}};
    contact_journal.append(parts, 3);
}
