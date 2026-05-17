extern bool tinyml_run(
    const float* input,
    float* output
);

int main()
{
    float in[1] = {1.0f};
    float out[1] = {0};

    tinyml_run(in, out);

    while (1)
    {
    }

    return 0;
}