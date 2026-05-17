extern "C" void* memcpy(void* dst, const void* src, unsigned int n);

bool tinyml_run(const float* input, float* output)
{
    memcpy(output, input, sizeof(float));
    return true;
}