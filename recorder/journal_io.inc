// Shared append path for frame, collision and optional event journals.
constexpr char journal_root[] = "sd:/libultimate/";
constexpr char run_prefix[] = "sd:/libultimate/run-";
constexpr char continuous_marker[] = "sd:/libultimate/continuous-journal.on";
constexpr char current_run_file[] = "sd:/libultimate/current-run.bin";
char run_directory[sizeof(run_prefix) + 16]{};

bool write_run_reference(JournalSession id, bool ready) {
    nn::fs::FileHandle f{};
    if (nn::fs::OpenFile(&f, current_run_file, 6))
        return false;
    const JournalSession reference[] = {run_directory[0] ? id : 0, run_directory[0] ? ~id : 0};
    const bool ok =
        ready ? !nn::fs::WriteFile(f, 0, reference, sizeof(reference), {1}) : !nn::fs::SetFileSize(f, 0);
    nn::fs::CloseFile(f);
    return ok;
}

[[gnu::noinline]] bool reserve_run_directory(JournalSession& id) {
    const JournalSession initial = id;
    do {
        __builtin_memcpy(run_directory, run_prefix, sizeof(run_prefix) - 1);
        for (unsigned i = 0; i < 16; ++i)
            run_directory[sizeof(run_prefix) - 1 + i] = "0123456789abcdef"[(id >> (60 - 4 * i)) & 15];
        if (!nn::fs::CreateDirectory(run_directory))
            return true;
        nn::fs::DirectoryEntryType type;
        if (nn::fs::GetEntryType(&type, run_directory))
            break;
        ++id;
    } while (id != initial);
    run_directory[0] = 0;
    return false;
}

struct JournalPart {
    const void* data;
    unsigned size;
};
struct JournalFile {
    const char* legacy_path;
    JournalOffset bounded_size;
    char run_path[80]{};
    JournalOffset repair_from = -1;

    const char* path() const { return run_path[0] ? run_path : legacy_path; }

    bool create() {
        if (run_directory[0]) {
            const char* filename = legacy_path + sizeof(journal_root) - 1;
            unsigned n = 0;
            for (char c : run_directory) {
                if (!c)
                    break;
                run_path[n++] = c;
            }
            run_path[n++] = '/';
            while (*filename && n < sizeof(run_path) - 1)
                run_path[n++] = *filename++;
            if (*filename)
                return false;
            run_path[n] = 0;
            return !nn::fs::CreateFile(run_path, 0);
        }
        if (!nn::fs::CreateFile(legacy_path, 0))
            return true;
        nn::fs::DirectoryEntryType type;
        return !nn::fs::GetEntryType(&type, legacy_path) && type == nn::fs::File;
    }

    bool append(const JournalPart* parts, unsigned count, unsigned alignment = 1) {
        while (count && !parts[count - 1].size)
            --count;
        if (!count || !alignment)
            return false;
        JournalOffset bytes = 0;
        for (unsigned i = 0; i < count; ++i)
            bytes += parts[i].size;
        nn::fs::FileHandle file{};
        if (nn::fs::OpenFile(&file, path(), 6))
            return false;
        JournalOffset offset;
        bool ok = !nn::fs::GetFileSize(&offset, file) && offset >= 0;
        if (ok && repair_from >= 0) {
            ok = offset == repair_from ||
                 (offset > repair_from && !nn::fs::SetFileSize(file, repair_from));
            if (ok) {
                offset = repair_from;
                repair_from = -1;
            }
        }
        const JournalOffset limit = run_path[0] ? __INT64_MAX__ : bounded_size;
        ok = ok && offset % alignment == 0 && bytes <= limit && offset <= limit - bytes;
        const JournalOffset start = ok ? offset : 0;
        for (unsigned i = 0; ok && i < count; ++i) {
            if (!parts[i].size)
                continue;
            ok =
                !nn::fs::WriteFile(file, offset, parts[i].data, parts[i].size, {i + 1 == count ? 1 : 0});
            if (!ok) {
                // A short OS write must not become the prefix of the next packet.
                if (nn::fs::SetFileSize(file, start))
                    repair_from = start;
                break;
            }
            offset += parts[i].size;
        }
        nn::fs::CloseFile(file);
        return ok;
    }
};
